import asyncio
import httpx
from app import agents

def test_plan_and_partial_run(monkeypatch):
    monkeypatch.setenv('TAVILY_API_KEY','test-only')
    monkeypatch.setenv('GEMINI_API_KEY','test-only')
    monkeypatch.delenv('BRAVE_API_KEY',raising=False)
    active=0; peak=0
    async def search(client,query,topic):
        nonlocal active,peak
        active+=1;peak=max(peak,active);await asyncio.sleep(.005);active-=1
        return [{'url':'https://example.invalid/'+topic,'title':'Test fixture','excerpt':'Test fixture evidence only.'}]
    async def finance(*args):return {'status':'no match','metrics':{}}
    async def qualitative(*args):return []
    async def competitor(*args):return {'summary':'','competitors':[],'competitive_analysis':{}}
    async def fakepost(self,*args,**kwargs):
        return httpx.Response(200,json={'candidates':[{'content':{'parts':[{'text':'{"recommendations":[]}'}]}}]},request=httpx.Request('POST','https://example.invalid'))
    monkeypatch.setattr(agents.evidence,'tavily',search);monkeypatch.setattr(agents.analytics,'finance',finance);monkeypatch.setattr(agents.analytics,'qualitative',qualitative);monkeypatch.setattr(agents.competitive,'analyze',competitor);monkeypatch.setattr(httpx.AsyncClient,'post',fakepost)
    r=agents.new_run('test','Test fixture','Worldwide');snap=[];asyncio.run(agents.execute(r,lambda x:snap.append(x['status'])))
    assert len(r['agents'])==9 and peak>=2 and peak<=3
    assert r['status']=='partial' and r['agents']['finance']['status']=='unavailable'
    assert r['agents']['report']['status']=='completed' and 'finance' in r['outputs']['report']['unavailable_sections']
    assert r['agents']['competitor']['started']>=r['agents']['company']['finished'] and snap

def test_agent_persistence_and_config(monkeypatch):
    from app import main
    from test_support import signed_client
    client=signed_client(main.app)
    monkeypatch.delenv('GEMINI_API_KEY',raising=False)
    assert client.post('/api/agents',json={'company':'Test fixture'}).status_code==503
    monkeypatch.setenv('GEMINI_API_KEY','test-only');monkeypatch.setenv('TAVILY_API_KEY','test-only')
    async def execute(run,persist):
        run['status']='partial';run['events'].append({'agent':'company','event':'unavailable'});persist(run)
    monkeypatch.setattr(main,'execute',execute)
    response=client.post('/api/agents',json={'company':'Test fixture'});assert response.status_code==202
    id=response.json()['id'];assert client.get('/api/agents/'+id).json()['status']=='partial'
    assert any(r['id']==id for r in client.get('/api/agents').json())
    assert client.get('/api/agents/missing').status_code==404

def test_retry_and_observed_http_usage(monkeypatch):
    monkeypatch.setenv('TAVILY_API_KEY','test-only');monkeypatch.setenv('GEMINI_API_KEY','test-only')
    monkeypatch.delenv('BRAVE_API_KEY',raising=False)
    counts={}
    def handler(req):
        key=req.url.path;counts[key]=counts.get(key,0)+1
        if key=='/finance' and counts[key]==1:return httpx.Response(503)
        return httpx.Response(200,json={'usageMetadata':{'totalTokenCount':17}})
    original=httpx.AsyncClient
    def make_client(*args,**kwargs):return original(*args,transport=httpx.MockTransport(handler),**kwargs)
    monkeypatch.setattr(agents.httpx,'AsyncClient',make_client)
    async def search(*args):return []
    async def finance(client,company):
        r=await client.get('https://data.sec.gov/finance');r.raise_for_status()
        return {'metrics':{'revenue':[{'value':1}]}}
    monkeypatch.setattr(agents.evidence,'tavily',search);monkeypatch.setattr(agents.analytics,'finance',finance)
    r=agents.new_run('test','Test fixture','Worldwide');asyncio.run(agents.execute(r,lambda x:None))
    assert r['agents']['finance']['attempts']==2
    assert r['usage']['SEC']['requests']==2 and r['usage']['SEC']['http_errors']==1
    assert any(x['event']=='retry' for x in r['events'])

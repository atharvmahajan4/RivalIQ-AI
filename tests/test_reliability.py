import asyncio
import httpx
import pytest
from app import gemini, agents, limits


def test_fallback_and_backoff(monkeypatch):
    monkeypatch.setenv('GEMINI_ENABLE_FALLBACK','1');monkeypatch.delenv('GEMINI_FALLBACK_MODELS',raising=False)
    calls=[]; waits=[]
    async def sleep(n):waits.append(n)
    monkeypatch.setattr(gemini.asyncio,'sleep',sleep)
    def handler(r):
        calls.append(r.url.path)
        if r.method=='GET':return httpx.Response(200,json={'models':[{'name':'models/gemini-3.1-flash-lite','supportedGenerationMethods':['generateContent']},{'name':'models/gemini-4-pro','supportedGenerationMethods':['generateContent']}]})
        return httpx.Response(503 if '3.5' in r.url.path else 200,json={})
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            assert (await gemini.generate(c,'gemini-3.5-flash-lite',headers={},json={})).status_code==200
    asyncio.run(run());assert waits==[1,2];assert len(calls)==5 and '3.1-flash-lite' in calls[-1]

@pytest.mark.parametrize('status,headers',[(403,{}),(429,{'Retry-After':'120'})])
def test_stop_nonretryable_or_long_delay(status,headers):
    calls=[]
    def handler(r):calls.append(r);return httpx.Response(status,headers=headers)
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            with pytest.raises(httpx.HTTPStatusError):await gemini.generate(c,'gemini-3.5-flash-lite',headers={},json={})
    asyncio.run(run());assert len(calls)==1


def test_budget_stop():
    calls=[]
    async def hook(r):calls.append(r);raise limits.BudgetExceeded('fixture')
    async def run():
        async with httpx.AsyncClient(event_hooks={'request':[hook]},transport=httpx.MockTransport(lambda r:httpx.Response(200))) as c:
            with pytest.raises(limits.BudgetExceeded):await gemini.generate(c,'gemini-3.5-flash-lite',headers={},json={})
    asyncio.run(run());assert len(calls)==1


def test_checkpoint_resume(monkeypatch):
    old=agents.new_run('fixture','Tesla','Worldwide');old['status']='partial'
    for name in ('company','news','finance','pricing','sentiment','report'):
        old['agents'][name]['status']='completed';old['outputs'][name]={'saved':name}
    old['agents']['competitor']['status']='failed';old['usage']={'Gemini':{'requests':5}}
    run=agents.prepare_retry(old)
    assert run['id']==old['id'] and run['usage']==old['usage']
    assert set(run['outputs'])=={'company','news','finance','pricing','sentiment'}
    assert run['agents']['report']['status']=='queued' and old['agents']['report']['status']=='completed'
    # Execution must not call already completed finance or qualitative workers.
    calls=[]
    async def forbidden(*a):raise AssertionError('checkpoint unexpectedly re-executed')
    async def search(*a):calls.append('search');return [{'url':'https://example.invalid/competitor','excerpt':'fixture'}]
    async def analyze(*a):return {'summary':'','competitors':[],'competitive_analysis':{}}
    async def post(self,*a,**kw):return httpx.Response(200,json={'candidates':[{'content':{'parts':[{'text':'{"recommendations":[]}'}]}}]},request=httpx.Request('POST','https://example.invalid'))
    monkeypatch.setenv('TAVILY_API_KEY','fixture');monkeypatch.setenv('GEMINI_API_KEY','fixture')
    monkeypatch.setattr(agents.evidence,'tavily',search);monkeypatch.setattr(agents.analytics,'finance',forbidden);monkeypatch.setattr(agents.analytics,'qualitative',forbidden);monkeypatch.setattr(agents.competitive,'analyze',analyze);monkeypatch.setattr(httpx.AsyncClient,'post',post)
    asyncio.run(agents.execute(run,lambda r:None));assert calls==['search'];assert run['agents']['finance']['status']=='completed';assert run['agents']['competitor']['status']=='completed';assert run['agents']['report']['status']=='completed'


def test_retry_endpoint_is_scoped_and_persistent(monkeypatch):
    from app import main
    from test_support import signed_client
    import json,uuid
    from sqlalchemy import insert
    a=signed_client(main.app);b=signed_client(main.app);uid=a.get('/api/auth/me').json()['id'];rid=str(uuid.uuid4())
    run=agents.new_run(rid,'Fixture','Worldwide');run['status']='interrupted';run['agents']['company']['status']='completed';run['outputs']['company']={'sources':[]}
    with main.engine.begin() as c:
        c.execute(insert(main.agent_runs).values(id=rid,owner_id=uid,created=run['created'],payload=json.dumps(run)))
        c.execute(insert(main.job_table).values(id=rid,owner_id=uid,state='finished',created=run['created']))
    async def fake(run,persist):
        assert run['outputs']['company']=={'sources':[]};run['status']='completed';persist(run)
    monkeypatch.setattr(main,'execute',fake)
    assert b.post('/api/agents/'+rid+'/retry').status_code==404
    assert a.post('/api/agents/'+rid+'/retry').json()['id']==rid
    assert a.get('/api/agents/'+rid).json()['status']=='completed'
    assert a.post('/api/agents/'+rid+'/retry').status_code==409

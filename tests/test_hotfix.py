import asyncio
import httpx
import pytest
from app.issuer import resolve
from app.verification import extract, adjudicate, judge
from app.diagnostics import describe

REG={'0':{'ticker':'TSLA','title':'Tesla, Inc.','cik_str':1},'1':{'ticker':'F','title':'Ford Motor Co','cik_str':2}}

def test_issuer():
    assert resolve('tesla',REG)['ticker']=='TSLA'
    assert resolve('F',REG)['cik_str']==2
    assert resolve('Tesla', {**REG,'2':{'ticker':'XYZ','title':'Tesla Ltd','cik_str':3}}) is None
    assert resolve('Tes',REG) is None

def test_null_claim_fields():
    assert extract({'company':'X','summary':None,'competitive_analysis':{'strengths':None},'competitors':[{'name':'Y','reason':'Claim [1]','source_ids':None}]})[0]['citation_ids']==[1]
    with pytest.raises(ValueError): adjudicate([],None)

def test_judge_malformed(monkeypatch):
    monkeypatch.setenv('GEMINI_API_KEY','test-only')
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r:httpx.Response(200,json={'candidates':[{'content':{'parts':[{'text':'{"assessments":null}'}]}}]}))) as c:
            with pytest.raises(ValueError): await judge(c,'claim',[])
    asyncio.run(run())

def test_diagnostics_redact():
    req=httpx.Request('POST','https://generativelanguage.googleapis.com/private?key=SECRET')
    exc=httpx.HTTPStatusError('SECRET',request=req,response=httpx.Response(429,request=req,text='SECRET'))
    assert 'Gemini HTTP 429' in describe(exc) and 'SECRET' not in describe(exc)

def test_single_ticker_api(monkeypatch):
    from app import main
    from test_support import signed_client
    monkeypatch.setenv('SEC_USER_AGENT','fixture')
    async def compare(names,region,currency):return {'companies':names,'created':'2026-01-01'}
    monkeypatch.setattr(main,'compare',compare)
    assert signed_client(main.app).post('/api/analytics',json={'companies':['TSLA','F']}).status_code==200

def test_agent_verification_invalid_response(monkeypatch):
    from app import agents
    monkeypatch.setenv('TAVILY_API_KEY','fixture');monkeypatch.setenv('GEMINI_API_KEY','fixture')
    monkeypatch.delenv('BRAVE_API_KEY',raising=False)
    async def search(*a):return [{'url':'https://example.invalid/a','excerpt':'fixture'}]
    async def finance(*a):return {'metrics':{}}
    async def qualitative(*a):return []
    async def analyze(*a):return {'summary':'Claim [1].','competitors':[],'competitive_analysis':{}}
    async def fresh(*a):return [{'id':1,'url':'https://other.invalid','domain':'other.invalid','excerpt':'fixture'}],[]
    async def judge(*a):return None
    async def post(self,*a,**kw):return httpx.Response(200,json={'candidates':[{'content':{'parts':[{'text':'{"recommendations":[]}'}]}}]},request=httpx.Request('POST','https://example.invalid'))
    for obj,name,fn in [(agents.evidence,'tavily',search),(agents.analytics,'finance',finance),(agents.analytics,'qualitative',qualitative),(agents.competitive,'analyze',analyze),(agents.verification,'fresh_search',fresh),(agents.verification,'judge',judge),(httpx.AsyncClient,'post',post)]:monkeypatch.setattr(obj,name,fn)
    run=agents.new_run('test','X','Worldwide');asyncio.run(agents.execute(run,lambda r:None))
    assert run['agents']['verification']['status']=='unavailable'
    assert run['outputs']['verification']['claims'][0]['status']=='unverified'
    assert run['agents']['report']['status']=='completed'

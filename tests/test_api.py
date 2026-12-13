import os

from test_support import signed_client
from app import main
client=signed_client(main.app)

def test_status_and_ui():
    assert client.get('/api/status').json()['database']=='sqlite'
    assert 'RivalIQ' in client.get('/').text
    assert client.get('/app.js').status_code==200

def test_missing_keys(monkeypatch):
    monkeypatch.delenv('TAVILY_API_KEY',raising=False)
    monkeypatch.delenv('GEMINI_API_KEY',raising=False)
    assert client.post('/api/research',json={'company':'Zoho'}).status_code==503
    assert client.post('/api/research',json={'company':' '}).status_code==422

def test_save_and_delete(monkeypatch):
    monkeypatch.setenv('TAVILY_API_KEY','test-only')
    monkeypatch.setenv('GEMINI_API_KEY','test-only')
    async def fixture(*args): return {'summary':'Test fixture only','competitors':[],'sources':[],'limitations':[],'workflow':[]}
    monkeypatch.setattr(main,'orchestrate',fixture)
    r=client.post('/api/research',json={'company':'Test fixture'}); assert r.status_code==200
    id=r.json()['id']; assert any(x['id']==id for x in client.get('/api/reports').json())
    assert client.get('/api/reports/'+id).json()['summary']=='Test fixture only'
    assert client.delete('/api/reports/'+id).status_code==200
    assert client.get('/api/reports/'+id).status_code==404

def test_discovery_persistence_and_validation(monkeypatch):
    calls=[]
    async def fixture(q,country,page):
        calls.append((q,country,page))
        return {'records':[{'lei':'TEST0000000000000001','name':'Test fixture only','country':'IN','source_url':'https://example.invalid'}], 'page':page,'has_next':False,'total':1}
    monkeypatch.setattr(main,'discover',fixture)
    for _ in range(2):
        response=client.get('/api/companies',params={'q':'Test','country':'IN','page':2})
        assert response.status_code==200 and response.json()['records'][0]['retrieved_at']
    assert calls==[('Test','IN',2)]*2
    assert sum(x['lei']=='TEST0000000000000001' for x in client.get('/api/companies/saved').json())==1
    assert client.get('/api/companies?q=Test&country=IND').status_code==422
    assert client.get('/api/companies?q=Test&page=0').status_code==422

def test_discovery_failure(monkeypatch):
    import httpx
    async def fail(*args): raise httpx.ConnectError('fixture')
    monkeypatch.setattr(main,'discover',fail)
    assert client.get('/api/companies?q=Test').status_code==502

def test_registry_adapter(monkeypatch):
    import asyncio
    from app import discovery
    class FakeClient:
        def __init__(self,**kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self,*args): pass
        async def get(self,url,params,headers):
            assert url==discovery.BASE and params['filter[entity.legalAddress.country]']=='JP'
            class Response:
                def raise_for_status(self): pass
                def json(self):
                    return {'data':[{'id':'TEST0000000000000002','attributes':{'entity':{'legalName':{'name':'Test fixture only'},'legalAddress':{'country':'JP','city':'Fixture'},'status':'ACTIVE'},'registration':{'status':'ISSUED'}}}], 'meta':{'pagination':{'total':21,'lastPage':2}}}
            return Response()
    monkeypatch.setattr(discovery.httpx,'AsyncClient',FakeClient)
    result=asyncio.run(discovery.discover('Test','JP',1))
    assert result['records'][0]['name']=='Test fixture only' and result['has_next'] and result['total']==21

def test_evidence_persistence(monkeypatch):
    monkeypatch.setenv('BRAVE_API_KEY','fixture')
    async def fixture(*args): return {'sources':[], 'retrieved_at':'2026-01-01T00:00:00Z','attempts':{},'missing_categories':[],'limitations':[]}
    monkeypatch.setattr(main,'collect',fixture)
    r=client.post('/api/evidence',json={'company':'Fixture'}); assert r.status_code==200
    id=r.json()['id']; assert client.get('/api/evidence/'+id).json()['company']=='Fixture'
    assert any(x['id']==id for x in client.get('/api/evidence').json())

def test_verification_persistence(monkeypatch):
    import json
    from sqlalchemy import insert
    rid='verification-test'
    uid=client.get('/api/auth/me').json()['id']
    record={'id':rid,'company':'Test fixture','summary':'Claim.','sources':[],'competitors':[]}
    with main.engine.begin() as c:
        c.execute(main.delete(main.reports).where(main.reports.c.id==rid))
        c.execute(insert(main.reports).values(id=rid,owner_id=uid,company='Test fixture',region='Worldwide',created='2026-01-01',payload=json.dumps(record)))
    monkeypatch.setenv('GEMINI_API_KEY','test-only'); monkeypatch.setenv('TAVILY_API_KEY','test-only')
    async def fixture(report): return {'claims':[],'created':'2026-01-01','unchecked_count':0,'limitations':[]}
    monkeypatch.setattr(main,'verify',fixture)
    assert client.post('/api/reports/'+rid+'/verify').status_code==200
    assert client.get('/api/reports/'+rid+'/verification').json()['report_id']==rid
    assert client.delete('/api/reports/'+rid).status_code==200
    assert client.get('/api/reports/'+rid+'/verification').status_code==404

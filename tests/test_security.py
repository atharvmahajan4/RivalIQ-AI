import json, time
from fastapi.testclient import TestClient
from sqlalchemy import insert, select
from app import main, security, limits
from test_support import signed_client

def test_auth_csrf_logout():
    c=TestClient(main.app)
    assert c.get('/api/reports').status_code==401
    assert c.post('/api/auth/signup',json={'email':'a@example.invalid','password':'test-password-12345'}).status_code==403
    c=signed_client(main.app); token=c.cookies[security.COOKIE]
    assert c.get('/api/auth/me').status_code==200
    assert c.post('/api/auth/logout').status_code==200
    assert c.get('/api/reports').status_code==401
    c.cookies.set(security.COOKIE,token);assert c.get('/api/reports').status_code==401

def test_tenant_access(monkeypatch):
    a,b=signed_client(main.app),signed_client(main.app)
    monkeypatch.setenv('TAVILY_API_KEY','test-only');monkeypatch.setenv('GEMINI_API_KEY','test-only')
    async def research(*args):return {'summary':'private fixture','sources':[],'competitors':[],'limitations':[]}
    monkeypatch.setattr(main,'orchestrate',research)
    r=a.post('/api/research',json={'company':'Private fixture'});assert r.status_code==200,r.text
    rid=r.json()['id']
    assert a.get('/api/reports/'+rid).status_code==200
    assert b.get('/api/reports/'+rid).status_code==404
    assert b.delete('/api/reports/'+rid).status_code==404
    assert b.get('/api/export/research/'+rid+'/csv').status_code==404
    assert b.post('/api/strategy/'+rid).status_code==404
    assert b.post('/api/knowledge/index/'+rid).status_code==404
    assert not any(x['id']==rid for x in b.get('/api/reports').json())
    w=a.post('/api/watchlist',json={'company':'Private fixture'}).json()['id']
    assert b.delete('/api/watchlist/'+w).status_code==404
    assert b.post('/api/watchlist/'+w+'/check').status_code==404
    assert b.get('/api/executive').json()['counts']['reports']==0

def test_password_and_rate(monkeypatch):
    h=security.password_hash('test-password-12345');assert security.verify_password('test-password-12345',h);assert not security.verify_password('incorrect-password',h);assert h!=security.password_hash('test-password-12345')
    a=signed_client(main.app);monkeypatch.setenv('USER_API_PER_MINUTE','2')
    assert a.get('/api/status').status_code==200;assert a.get('/api/status').status_code==200;assert a.get('/api/status').status_code==429

def test_legacy_quarantine_and_headers():
    a=signed_client(main.app)
    with main.engine.begin() as c:c.execute(insert(main.reports).values(id='legacy-private',company='Legacy',payload='{}'))
    assert a.get('/api/reports/legacy-private').status_code==404
    r=a.get('/');assert 'script-src' in r.headers['content-security-policy'];assert r.headers['x-frame-options']=='DENY'

def test_interrupted_recovery():
    a=signed_client(main.app);uid=a.get('/api/auth/me').json()['id'];rid='interrupted-fixture'
    with main.engine.begin() as c:
        c.execute(insert(main.agent_runs).values(id=rid,owner_id=uid,created='2026',payload=json.dumps({'id':rid,'status':'running','company':'Fixture','region':'Worldwide','created':'2026'})))
        c.execute(insert(main.job_table).values(id=rid,owner_id=uid,state='running',created='2026'))
    with TestClient(main.app):pass
    assert a.get('/api/agents/'+rid).json()['status']=='interrupted'

def test_per_account_budget(monkeypatch):
    monkeypatch.setenv('USER_DAILY_PROVIDER_LIMIT','1');monkeypatch.setenv('DAILY_PROVIDER_REQUEST_LIMIT','10000')
    import pytest,uuid
    token=security.owner.set(str(uuid.uuid4()))
    try:
        limits.reserve()
        with pytest.raises(limits.BudgetExceeded):limits.reserve()
    finally:security.owner.reset(token)

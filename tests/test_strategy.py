import io
from app import strategy,exports,main
from test_support import signed_client

S={'id':1,'url':'https://example.invalid/a','title':'Fixture','excerpt':'A sufficiently long test evidence quotation.'}
def test_strategy_quotes():
    f={'kind':'market_gap','hypothesis':'test only','action':'test','validation':'test','evidence':[{'source_id':1,'quote':S['excerpt']}]}
    assert len(strategy.normalize({'findings':[f]},[S]))==1
    f['evidence'][0]['quote']='fabricated quotation'
    assert strategy.normalize({'findings':[f]},[S])==[]

def test_changes():
    assert strategy.changes([S],[S])==[]
    assert strategy.changes([S],[{**S,'excerpt':'changed'}])[0]['kind']=='snippet_changed'
    assert strategy.changes([], [S])[0]['kind']=='new_source'
    assert strategy.changes([S],[])==[]

def test_watch_api(monkeypatch):
    c=signed_client(main.app);r=c.post('/api/watchlist',json={'company':'Fixture','interval_hours':6});assert r.status_code==200;id=r.json()['id']
    async def collect(*args):return {'sources':[S]}
    monkeypatch.setattr(main,'collect',collect)
    assert c.post(f'/api/watchlist/{id}/check').json()['state']=='checked'
    before=len(c.get('/api/alerts').json())
    async def changed(*args):return {'sources':[{**S,'excerpt':'changed'}]}
    monkeypatch.setattr(main,'collect',changed)
    assert c.post(f'/api/watchlist/{id}/check').json()['state']=='checked'
    assert len(c.get('/api/alerts').json())==before+1
    async def fail(*args):raise RuntimeError('test only')
    monkeypatch.setattr(main,'collect',fail)
    r=c.post(f'/api/watchlist/{id}/check').json();assert r['state']=='failed' and r['snapshot'][0]['excerpt']=='changed'
    assert c.delete(f'/api/watchlist/{id}').status_code==200

def test_exports():
    from openpyxl import load_workbook
    r={'company':'=1+1','region':'test','summary':'fixture','sources':[S]}
    assert exports.export(r,'pdf')[0].startswith(b'%PDF')
    assert b"'=1+1" in exports.export(r,'csv')[0]
    w=load_workbook(io.BytesIO(exports.export(r,'xlsx')[0]));assert w.active['B2'].data_type=='s'

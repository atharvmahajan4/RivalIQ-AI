import asyncio
import httpx
from app.analytics import annual_facts, convert, validate_findings

def test_annual_and_growth():
    def row(start,end,value,form='10-K'):
        return dict(start=start,end=end,val=value,form=form,filed='2025-03-01',accn='0000000001-25-000001')
    data={'cik':1,'facts':{'us-gaap':{'Revenues':{'units':{'USD':[row('2024-01-01','2024-12-31',120),row('2023-01-01','2023-12-31',100),row('2024-10-01','2024-12-31',30,'10-Q')]}}}}}
    rows=annual_facts(data)['revenue'];assert len(rows)==2 and rows[0]['growth_pct']==20 and rows[1]['growth_pct'] is None

def test_fx_actual_response_and_failure():
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda req:httpx.Response(200,json={'base':'USD','date':'2024-12-31','rates':{'EUR':0.9}}))) as c:
            r=await convert(c,{'currency':'USD','end':'2024-12-31','value':100},'EUR');assert r['normalized_value']==90
            r=await convert(c,{'currency':'USD','end':'2024-12-31','value':100},'INR');assert r['normalized_value'] is None
    asyncio.run(run())

def test_quote_and_price_validation():
    src=[{'id':1,'excerpt':'The plan costs $10 per month.','url':'https://example.invalid','title':'Fixture'}]
    raw=[{'source_id':1,'label':'Plan','quote':src[0]['excerpt'],'price_text':'$99'},{'source_id':1,'label':'Fake','quote':'invented evidence','price_text':'$99'}]
    out=validate_findings(raw,src,'pricing');assert len(out)==1 and out[0]['price_text'] is None

def test_api_comparison(monkeypatch):
    from app import main
    from test_support import signed_client
    monkeypatch.setenv('SEC_USER_AGENT','fixture')
    async def fixture(names,region,currency):return {'companies':[{'company':n} for n in names],'created':'2025-01-01','region':region,'currency':currency,'limitations':[]}
    monkeypatch.setattr(main,'compare',fixture)
    c=signed_client(main.app); assert c.post('/api/analytics',json={'companies':['AAPL','aapl']}).status_code==422
    r=c.post('/api/analytics',json={'companies':['AAPL','MSFT']});assert r.status_code==200 and any(x['id']==r.json()['id'] for x in c.get('/api/analytics').json())

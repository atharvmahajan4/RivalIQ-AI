import asyncio
from app.verification import extract, adjudicate, verify

def test_extract():
    c=extract({'summary':'Example claim [1]. Another claim [99].','company':'Example','competitors':[]})
    assert [x['citation_ids'] for x in c]==[[1],[99]]

def test_conflict_and_invalid_quotes():
    sources=[{'id':1,'domain':'a.example','excerpt':'supports text'},{'id':2,'domain':'b.example','excerpt':'opposes text'}]
    a=[{'id':1,'stance':'supports','quote':'supports text'},{'id':2,'stance':'contradicts','quote':'opposes text'}]
    assert adjudicate(sources,a)[0]=='conflicting'
    assert adjudicate(sources,[{**a[0],'quote':'invented'}])[0]=='unverified'
    assert adjudicate(sources,a[:1])[0]=='partially supported'

def test_independent_domains():
    s=[{'id':i,'domain':d,'excerpt':'text'} for i,d in [(1,'a.example'),(2,'a.example'),(3,'b.example')]]
    a=[{'id':i,'stance':'supports','quote':'text'} for i in (1,2,3)]
    assert adjudicate(s,a[:2])[0]=='partially supported'
    assert adjudicate(s,a)[0]=='corroborated'

def test_missing_evidence(monkeypatch):
    async def empty(*args): return [],[]
    monkeypatch.setattr('app.verification.fresh_search',empty)
    r=asyncio.run(verify({'company':'Example','summary':'Claim [99].','sources':[]}))
    assert r['claims'][0]['status']=='unverified'
    assert r['claims'][0]['invalid_citation_ids']==[99]

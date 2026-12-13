import asyncio
import httpx
from app import evidence

def test_fallback_and_dedup(monkeypatch):
    monkeypatch.setenv('TAVILY_API_KEY','fixture'); monkeypatch.setenv('BRAVE_API_KEY','fixture'); monkeypatch.delenv('SEC_USER_AGENT',raising=False)
    async def fail(*a): raise httpx.ConnectError('fixture')
    async def fallback(client,query,topic): return [{'url':'https://example.invalid/a#fragment','title':'Fixture','excerpt':'Fixture only'}] if topic!='news' else []
    monkeypatch.setattr(evidence,'tavily',fail); monkeypatch.setattr(evidence,'brave',fallback)
    r=asyncio.run(evidence.collect('Fixture','Worldwide'))
    assert len(r['sources'])==1 and r['missing_categories']==['news']
    assert r['attempts']['company']==[{'provider':'Tavily','status':'failed'},{'provider':'Brave','status':'returned'}]
    assert r['sources'][0]['categories']==['company','competitors','finance']

def test_empty(monkeypatch):
    for k in ['TAVILY_API_KEY','BRAVE_API_KEY','SEC_USER_AGENT']: monkeypatch.delenv(k,raising=False)
    import pytest
    with pytest.raises(evidence.EvidenceUnavailable): asyncio.run(evidence.collect('Fixture','Worldwide'))

def test_url_validation():
    assert evidence.normalize_url('javascript:alert(1)') is None
    assert evidence.normalize_url('https://user:pass@example.invalid') is None
    assert evidence.normalize_url('https://EXAMPLE.invalid/a#x')=='https://example.invalid/a'

import asyncio
import pytest
from sqlalchemy import create_engine,MetaData,insert
from app import intelligence,jobs,limits

def test_cosine_and_index(monkeypatch):
    e=create_engine('sqlite://');m=MetaData();d=intelligence.table(m);m.create_all(e)
    async def embed(*args):return [1.0]+[0.0]*767
    monkeypatch.setattr(intelligence,'embed',embed)
    s={'url':'https://example.invalid/a','excerpt':'fixture only','title':'fixture'}
    assert asyncio.run(intelligence.index(e,d,None,[s]))==1
    assert asyncio.run(intelligence.index(e,d,None,[s]))==0
    r=asyncio.run(intelligence.retrieve(e,d,None,'fixture'))
    assert r[0]['similarity']==1 and 'embedding' not in r[0]

def test_atomic_claim():
    e=create_engine('sqlite://');m=MetaData();j=jobs.table(m);m.create_all(e)
    with e.begin() as c:c.execute(insert(j).values(id='a',state='queued',created='2026'))
    assert jobs.pending(e,j)==['a'];assert jobs.claim(e,j,'a');assert not jobs.claim(e,j,'a');jobs.finish(e,j,'a');assert not jobs.pending(e,j)

def test_budget(monkeypatch):
    e=create_engine('sqlite://');m=MetaData();monkeypatch.setattr(limits,'engine',limits.engine);monkeypatch.setattr(limits,'counters',limits.counters);monkeypatch.setattr(limits,'user_counters',limits.user_counters);limits.configure(e,m);m.create_all(e);monkeypatch.setenv('DAILY_PROVIDER_REQUEST_LIMIT','2')
    limits.reserve();limits.reserve()
    with pytest.raises(limits.BudgetExceeded):limits.reserve()
    assert limits.usage()['reserved_requests']==2

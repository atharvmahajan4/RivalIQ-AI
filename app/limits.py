"""Database-backed daily provider request limit; optional Redis search cache."""
import os,json,hashlib
from datetime import datetime,timezone
from sqlalchemy import Table,Column,String,Integer,select,update
from app.security import owner
import httpx
engine=None; counters=None; user_counters=None

def configure(e,metadata):
    global engine,counters,user_counters
    engine=e;counters=Table('provider_daily_usage',metadata,Column('day',String(10),primary_key=True),Column('count',Integer,nullable=False))

    user_counters=Table('provider_user_usage',metadata,Column('key',String(80),primary_key=True),Column('count',Integer,nullable=False))

class BudgetExceeded(httpx.RequestError):pass

def reserve():
    if engine is None:return
    from sqlalchemy.dialects.sqlite import insert as si
    from sqlalchemy.dialects.postgresql import insert as pi
    day=datetime.now(timezone.utc).date().isoformat();limit=max(1,int(os.getenv('DAILY_PROVIDER_REQUEST_LIMIT','300')))
    with engine.begin() as c:
        stmt=(pi if engine.dialect.name=='postgresql' else si)(counters).values(day=day,count=0);c.execute(stmt.on_conflict_do_nothing(index_elements=['day']))
        r=c.execute(update(counters).where(counters.c.day==day,counters.c.count<limit).values(count=counters.c.count+1))
        if not r.rowcount:raise BudgetExceeded('Daily provider request budget exhausted')
        uid=owner.get()
        if uid:
            key=day+':'+uid; cap=max(1,int(os.getenv('USER_DAILY_PROVIDER_LIMIT','60')))
            stmt=(pi if engine.dialect.name=='postgresql' else si)(user_counters).values(key=key,count=0)
            c.execute(stmt.on_conflict_do_nothing(index_elements=['key']))
            if not c.execute(update(user_counters).where(user_counters.c.key==key,user_counters.c.count<cap).values(count=user_counters.c.count+1)).rowcount:raise BudgetExceeded('User daily provider budget exhausted')

async def budget_hook(request):reserve()

def usage():
    day=datetime.now(timezone.utc).date().isoformat()
    with engine.connect() as c:n=c.execute(select(counters.c.count).where(counters.c.day==day)).scalar_one_or_none() or 0
    return {'date':day,'reserved_requests':n,'limit':max(1,int(os.getenv('DAILY_PROVIDER_REQUEST_LIMIT','200'))),'redis_configured':bool(os.getenv('REDIS_URL'))}

async def cached(provider,query,topic,fetch):
    url=os.getenv('REDIS_URL'); redis=None;key='rivaliq:v7:'+hashlib.sha256(json.dumps([owner.get(),provider,query,topic]).encode()).hexdigest()
    if url:
        try:
            import redis.asyncio as rd
            redis=rd.from_url(url,socket_connect_timeout=1,socket_timeout=1);raw=await redis.get(key)
            if raw:
                await redis.aclose();return json.loads(raw)
        except Exception:
            if redis:await redis.aclose()
            redis=None
    try:
        rows=await fetch()
        if redis and rows:
            try:await redis.set(key,json.dumps(rows),ex=3600)
            except Exception:pass
        return rows
    finally:
        if redis:await redis.aclose()

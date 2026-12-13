from app.limits import budget_hook
from app.diagnostics import describe
from app import security
import hashlib
from app import intelligence, jobs, limits, strategy, exports
from fastapi.responses import Response
import asyncio
from contextlib import asynccontextmanager
import os, json, uuid, datetime, logging
from pathlib import Path
from typing import Literal
import httpx
from fastapi import FastAPI, HTTPException, Query, BackgroundTasks
from app.discovery import discover
from app.analytics import compare
from app.verification import verify
from app.competitive import analyze
from app.evidence import collect, EvidenceUnavailable
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, MetaData, Table, Column, String, Text, select, delete, insert, update

log = logging.getLogger('rivaliq')
url = os.getenv('DATABASE_URL', 'sqlite:///./rivaliq.db')
if url.startswith('postgres://'): url = 'postgresql+psycopg://' + url[len('postgres://'):]
if url.startswith('postgresql://'): url = 'postgresql+psycopg://' + url[len('postgresql://'):]
engine = create_engine(url, connect_args={'check_same_thread': False} if url.startswith('sqlite') else {}, pool_pre_ping=True)
metadata = MetaData()
reports = Table('reports', metadata, Column('id', String(36), primary_key=True), Column('company', String(150)), Column('region', String(100)), Column('created', String(40)), Column('payload', Text))
companies = Table('discovered_companies', metadata, Column('lei', String(20), primary_key=True), Column('payload', Text), Column('retrieved', String(40)))
evidence_runs = Table('evidence_runs', metadata, Column('id', String(36), primary_key=True), Column('company', String(150)), Column('created', String(40)), Column('payload', Text))
verification_runs = Table("verification_runs", metadata, Column("id", String(36), primary_key=True), Column("report_id", String(36)), Column("created", String(40)), Column("payload", Text))
analytics_runs = Table('analytics_runs', metadata, Column('id', String(36), primary_key=True), Column('created', String(40)), Column('payload', Text))
agent_runs = Table("agent_runs", metadata, Column("id", String(36), primary_key=True), Column("created", String(40)), Column("payload", Text))
docs=intelligence.table(metadata)
job_table=jobs.table(metadata)
limits.configure(engine,metadata)
strategy_runs, watchlist, watch_alerts = strategy.tables(metadata)
tenant_tables=[reports,companies,evidence_runs,verification_runs,analytics_runs,agent_runs,docs,job_table,strategy_runs,watchlist,watch_alerts]
for t in tenant_tables:t.append_column(Column('owner_id',String(36)))
metadata.create_all(engine)
security.migrate(engine,tenant_tables)
security.scope(engine,tenant_tables)
intelligence.setup_vector(engine)

@asynccontextmanager
async def lifespan(app):
    # Single worker deployment only: recover interrupted runs at startup without automatically rebilling.
    with engine.begin() as c:
        for id,payload in c.execute(select(agent_runs.c.id,agent_runs.c.payload).join(job_table,job_table.c.id==agent_runs.c.id).where(job_table.c.state=='running')).all():
            run=json.loads(payload);run['status']='interrupted';c.execute(update(agent_runs).where(agent_runs.c.id==id).values(payload=json.dumps(run)))
        c.execute(update(job_table).where(job_table.c.state=='running').values(state='finished'))
    async def poll():
        while True:
            for id in jobs.pending(engine,job_table)[:1]:
                await launch_job(id)
            await asyncio.sleep(2)
    async def monitor():
        while True:
            try:
                if os.getenv("ENABLE_MONITORING")=="1": await monitor_due()
            except Exception: log.exception("Monitoring cycle failed")
            await asyncio.sleep(60)
    monitoring=asyncio.create_task(monitor())
    worker=asyncio.create_task(poll())
    try: yield
    finally:
        worker.cancel(); monitoring.cancel()
        await asyncio.gather(worker,monitoring,return_exceptions=True)
app = FastAPI(title='RivalIQ AI', version='1.0.3',lifespan=lifespan)
security.install(app,engine,metadata)

class Research(BaseModel):
    company: str = Field(min_length=1, max_length=150, pattern=r'.*\S.*')
    region: str = Field(default='Worldwide', min_length=2, max_length=100)

class ProviderError(Exception): pass

async def orchestrate(company, region):
    try: evidence = await collect(company, region)
    except EvidenceUnavailable as e: raise ProviderError(str(e)) from None
    async with httpx.AsyncClient(event_hooks={"request":[budget_hook]},timeout=40) as client:
        analysis=await analyze(client,company,region,evidence['sources'])
    analysis['limitations'].extend(evidence['limitations'])
    analysis['limitations'].append('Relevance score counts evidence-linked overlap dimensions (0–4), not probability, market share or independent verification. Quotes are validated against snippets; semantic relevance is AI-assessed.')
    if evidence['missing_categories']: analysis['limitations'].append('Missing evidence categories: '+', '.join(evidence['missing_categories']))
    return {**evidence, **analysis, 'workflow':['Live evidence collection','Competitor discovery','Structured competitive analysis']}

@app.get('/api/status')
def status():
    with engine.connect() as c: c.execute(select(reports.c.id).limit(1))
    return {'version':'1.0.3','database':engine.dialect.name,'search_configured':bool(os.getenv('TAVILY_API_KEY') or os.getenv('BRAVE_API_KEY') or os.getenv('SEC_USER_AGENT')),'brave_configured':bool(os.getenv('BRAVE_API_KEY')),'tavily_configured':bool(os.getenv('TAVILY_API_KEY')),'sec_configured':bool(os.getenv('SEC_USER_AGENT')),'ai_configured':bool(os.getenv('GEMINI_API_KEY')),'mode':'authenticated workspace'}

@app.post('/api/research')
async def research(req:Research):
    if not os.getenv('GEMINI_API_KEY') or not any(os.getenv(k) for k in ['TAVILY_API_KEY','BRAVE_API_KEY','SEC_USER_AGENT']): raise HTTPException(503,'Configure Gemini and at least one evidence provider.')
    try: result=await orchestrate(req.company.strip(),req.region.strip())
    except ProviderError as e: raise HTTPException(502,str(e)) from None
    except (httpx.HTTPError,ValueError,KeyError,TypeError,IndexError,AttributeError) as exc:
        log.warning('Research provider returned an error')
        raise HTTPException(502,describe(exc)) from None
    record={'id':str(uuid.uuid4()),'company':req.company.strip(),'region':req.region.strip(),'created':datetime.datetime.now(datetime.timezone.utc).isoformat(),**result}
    with engine.begin() as c: c.execute(insert(reports).values(id=record['id'],company=record['company'],region=record['region'],created=record['created'],payload=json.dumps(record)))
    return record

@app.get('/api/reports')
def history():
    with engine.connect() as c: return [dict(r) for r in c.execute(select(reports.c.id,reports.c.company,reports.c.region,reports.c.created).order_by(reports.c.created.desc()).limit(100)).mappings()]

@app.get('/api/reports/{id}')
def get_report(id:str):
    with engine.connect() as c: row=c.execute(select(reports.c.payload).where(reports.c.id==id)).scalar_one_or_none()
    if row is None: raise HTTPException(404,'Report not found')
    return json.loads(row)

@app.delete('/api/reports/{id}')
def remove(id:str):
    with engine.begin() as c:
        result=c.execute(delete(reports).where(reports.c.id==id))
        if not result.rowcount: raise HTTPException(404,'Report not found')
        c.execute(delete(verification_runs).where(verification_runs.c.report_id==id))
    return {'deleted':True}

@app.get('/api/companies')
async def company_search(q: str = Query(min_length=2, max_length=150), country: str = Query(default='', pattern=r'^(?:[A-Z]{2})?$'), page: int = Query(default=1, ge=1, le=1000)):
    if len(q.strip()) < 2: raise HTTPException(422, 'Enter a legal company name.')
    try: result = await discover(q.strip(), country, page)
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(502, 'GLEIF registry unavailable. Retry later or use Research desk for web research with configured keys.') from None
    timestamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
    from sqlalchemy.dialects.sqlite import insert as sqlite_insert
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    with engine.begin() as c:
        for record in result['records']:
            record['retrieved_at'] = timestamp
            stmt = (pg_insert if engine.dialect.name == 'postgresql' else sqlite_insert)(companies).values(lei=hashlib.sha256((str(security.owner.get())+record['lei']).encode()).hexdigest()[:20], payload=json.dumps(record), retrieved=timestamp)
            c.execute(stmt.on_conflict_do_update(index_elements=['lei'], set_={'payload':stmt.excluded.payload,'retrieved':stmt.excluded.retrieved}))
    return result

@app.get('/api/companies/saved')
def saved_companies():
    with engine.connect() as c:
        return [json.loads(x) for x in c.execute(select(companies.c.payload).order_by(companies.c.retrieved.desc()).limit(100)).scalars()]

@app.post('/api/evidence')
async def collect_evidence(req: Research):
    if not any(os.getenv(k) for k in ['TAVILY_API_KEY','BRAVE_API_KEY','SEC_USER_AGENT']): raise HTTPException(503,'Configure Tavily, Brave or SEC contact settings first.')
    try: result=await collect(req.company.strip(),req.region.strip())
    except EvidenceUnavailable as e: raise HTTPException(502,str(e)) from None
    record={'id':str(uuid.uuid4()),'company':req.company.strip(),'region':req.region.strip(),**result}
    with engine.begin() as c: c.execute(insert(evidence_runs).values(id=record['id'],company=record['company'],created=record['retrieved_at'],payload=json.dumps(record)))
    return record

@app.get('/api/evidence')
def evidence_history():
    with engine.connect() as c: return [dict(r) for r in c.execute(select(evidence_runs.c.id,evidence_runs.c.company,evidence_runs.c.created).order_by(evidence_runs.c.created.desc()).limit(50)).mappings()]

@app.get('/api/evidence/{id}')
def evidence_detail(id:str):
    with engine.connect() as c: row=c.execute(select(evidence_runs.c.payload).where(evidence_runs.c.id==id)).scalar_one_or_none()
    if row is None: raise HTTPException(404,'Evidence run not found')
    return json.loads(row)

@app.post('/api/reports/{id}/verify')
async def verify_report(id: str):
    report=get_report(id)
    if not os.getenv('GEMINI_API_KEY') or not (os.getenv('TAVILY_API_KEY') or os.getenv('BRAVE_API_KEY')):
        raise HTTPException(503,'Verification requires Gemini and Tavily or Brave credentials.')
    record={'id':str(uuid.uuid4()),'report_id':id,**await verify(report)}
    with engine.begin() as c: c.execute(insert(verification_runs).values(id=record['id'],report_id=id,created=record['created'],payload=json.dumps(record)))
    return record

@app.get('/api/reports/{id}/verification')
def latest_verification(id: str):
    get_report(id)
    with engine.connect() as c: row=c.execute(select(verification_runs.c.payload).where(verification_runs.c.report_id==id).order_by(verification_runs.c.created.desc()).limit(1)).scalar_one_or_none()
    return json.loads(row) if row else None

class Comparison(BaseModel):
    companies: list[str] = Field(min_length=2,max_length=4)
    region: str = Field(default='Worldwide',min_length=2,max_length=100)
    currency: str = Field(default='USD',pattern=r'^[A-Z]{3}$')

@app.post('/api/analytics')
async def run_analytics(req: Comparison):
    names=[x.strip() for x in req.companies]
    if any(not 1<=len(x)<=150 for x in names) or len({x.casefold() for x in names})!=len(names): raise HTTPException(422,'Enter 2–4 distinct company names or tickers.')
    if not any(os.getenv(k) for k in ('SEC_USER_AGENT','TAVILY_API_KEY','BRAVE_API_KEY')): raise HTTPException(503,'Configure SEC contact or a search provider first.')
    record={'id':str(uuid.uuid4()),**await compare(names,req.region,req.currency)}
    with engine.begin() as c: c.execute(insert(analytics_runs).values(id=record['id'],created=record['created'],payload=json.dumps(record,allow_nan=False)))
    return record

@app.get('/api/analytics')
def analytics_history():
    with engine.connect() as c: return [json.loads(x) for x in c.execute(select(analytics_runs.c.payload).order_by(analytics_runs.c.created.desc()).limit(20)).scalars()]

from app.agents import new_run, execute, prepare_retry

def save_agent_run(run):
    with engine.begin() as c: c.execute(update(agent_runs).where(agent_runs.c.id==run['id']).values(payload=json.dumps(run,allow_nan=False)))

class AgentRequest(Research):
    language: Literal['en','hi','zh','ja','fr','de','es','ar','ko','pt']='en'

async def launch_job(id):
    with engine.connect() as c:uid=c.execute(select(job_table.c.owner_id).where(job_table.c.id==id)).scalar_one_or_none()
    if not uid:
        if security.owner.get() is None:jobs.finish(engine,job_table,id)
        return
    token=security.owner.set(uid)
    try:await launch_owned_job(id)
    finally:security.owner.reset(token)

async def launch_owned_job(id):
    if not jobs.claim(engine,job_table,id):return
    run=agent_detail(id)
    run['status']='running';save_agent_run(run)
    try:
        await execute(run,save_agent_run)
    except asyncio.CancelledError:
        run['status']='interrupted';save_agent_run(run)
        raise
    except Exception:
        log.exception('Agent run failed');run['status']='failed';save_agent_run(run)
    finally:jobs.finish(engine,job_table,id)

@app.post('/api/agents',status_code=202)
async def start_agents(req: AgentRequest, background: BackgroundTasks):
    if not os.getenv('GEMINI_API_KEY') or not any(os.getenv(k) for k in ('TAVILY_API_KEY','BRAVE_API_KEY')): raise HTTPException(503,'Configure Gemini and Tavily or Brave first.')
    run=new_run(str(uuid.uuid4()),req.company.strip(),req.region.strip());run['language']=req.language
    with engine.begin() as c:
        c.execute(insert(agent_runs).values(id=run['id'],created=run['created'],payload=json.dumps(run)))
        c.execute(insert(job_table).values(id=run['id'],state='queued',created=run['created']))
    background.add_task(launch_job,run['id'])
    return {'id':run['id'],'status':'queued'}

@app.post('/api/agents/{id}/retry',status_code=202)
async def retry_agent(id:str,background:BackgroundTasks):
    old=agent_detail(id)
    if old['status'] not in ('interrupted','failed','partial'):raise HTTPException(409,'Only interrupted, failed or partial runs can be restarted')
    run=prepare_retry(old)
    with engine.begin() as c:
        result=c.execute(update(job_table).where(job_table.c.id==id,job_table.c.state=='finished').values(state='queued'))
        if not result.rowcount:raise HTTPException(409,'Run is already queued or active')
        c.execute(update(agent_runs).where(agent_runs.c.id==id).values(payload=json.dumps(run,allow_nan=False)))
    background.add_task(launch_job,id)
    return {'id':id,'status':'queued'}

@app.get('/api/agents/{id}')
def agent_detail(id:str):
    with engine.connect() as c: row=c.execute(select(agent_runs.c.payload).where(agent_runs.c.id==id)).scalar_one_or_none()
    if row is None: raise HTTPException(404,'Agent run not found')
    return json.loads(row)

@app.get('/api/agents')
def agent_history():
    with engine.connect() as c: rows=[json.loads(x) for x in c.execute(select(agent_runs.c.payload).order_by(agent_runs.c.created.desc()).limit(30)).scalars()]
    return [{k:r[k] for k in ('id','company','region','created','status')} for r in rows]

class KnowledgeQuestion(BaseModel):
    question: str=Field(min_length=3,max_length=1000)
    language: Literal['en','hi','zh','ja','fr','de','es','ar','ko','pt']='en'

@app.get('/api/knowledge/status')
def knowledge_status():
    from sqlalchemy import func
    with engine.connect() as c: count=c.execute(select(func.count()).select_from(docs)).scalar_one()
    return {**limits.usage(),'documents':count,'vector_backend':'pgvector' if engine.dialect.name=='postgresql' and os.getenv('ENABLE_PGVECTOR')=='1' else 'bounded cosine scan'}

@app.post('/api/knowledge/index/{id}')
async def index_report(id:str):
    report=get_report(id)
    if not os.getenv('GEMINI_API_KEY'):raise HTTPException(503,'Gemini key required.')
    try:
        async with httpx.AsyncClient(timeout=25,event_hooks={'request':[budget_hook]}) as client:
            n=await intelligence.index(engine,docs,client,report['sources'])
    except (httpx.HTTPError,ValueError,KeyError,TypeError) as exc:raise HTTPException(502,describe(exc)+' Completed documents remain saved.') from None
    return {'indexed':n,**knowledge_status()}

@app.post('/api/knowledge/ask')
async def ask_knowledge(req:KnowledgeQuestion):
    if not os.getenv('GEMINI_API_KEY'):raise HTTPException(503,'Gemini key required.')
    try:
        async with httpx.AsyncClient(timeout=30,event_hooks={'request':[budget_hook]}) as client:
            sources=await intelligence.retrieve(engine,docs,client,req.question)
            return await intelligence.answer(client,req.question,req.language,sources)
    except (httpx.HTTPError,ValueError,KeyError,TypeError,IndexError) as exc:raise HTTPException(502,describe(exc)) from None

@app.post('/api/strategy/{id}')
async def create_strategy(id:str):
    report=get_report(id)
    if not os.getenv('GEMINI_API_KEY'):raise HTTPException(503,'Gemini key required.')
    try:
        async with httpx.AsyncClient(timeout=40,event_hooks={'request':[budget_hook]}) as client:
            findings=await strategy.generate(client,report)
    except (httpx.HTTPError,ValueError,KeyError,TypeError,IndexError,AttributeError) as exc:raise HTTPException(502,describe(exc)) from None
    record={'id':str(uuid.uuid4()),'created':strategy.now(),'report_id':id,'company':report['company'],'region':report['region'],'findings':findings,'sources':report['sources'],'limitations':['Strategic hypotheses, not validated market demand. Quotes are checked against snippets; meaning requires review.']}
    strategy.save(engine,strategy_runs,record);return record

@app.get('/api/strategy')
def strategy_history():return strategy.list_rows(engine,strategy_runs,30)

class WatchRequest(Research):
    interval_hours:int=Field(default=24,ge=6,le=168)

@app.post('/api/watchlist')
def add_watch(req:WatchRequest):
    if len(strategy.list_rows(engine,watchlist,101))>=100:raise HTTPException(409,'Watchlist limit reached.')
    row={'id':str(uuid.uuid4()),'created':strategy.now(),'company':req.company.strip(),'region':req.region.strip(),'interval_hours':req.interval_hours,'next_check':strategy.now(),'last_check':None,'snapshot':[],'state':'pending'}
    strategy.save(engine,watchlist,row);return row

@app.get('/api/watchlist')
def watches():return strategy.list_rows(engine,watchlist)

@app.delete('/api/watchlist/{id}')
def delete_watch(id:str):
    with engine.begin() as c:
        if not c.execute(delete(watchlist).where(watchlist.c.id==id)).rowcount:raise HTTPException(404,'Watch not found')
    return {'deleted':True}

async def check_watch(id):
    with engine.begin() as c:
        old=c.execute(select(watchlist.c.payload).where(watchlist.c.id==id)).scalar_one_or_none()
        if old is None:raise HTTPException(404,'Watch not found')
        row=json.loads(old)
        if row['state']=='checking' and row['next_check']>strategy.now():raise HTTPException(409,'Check already running')
        row['state']='checking';row['next_check']=(datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(minutes=15)).isoformat()
        if not c.execute(update(watchlist).where(watchlist.c.id==id,watchlist.c.payload==old).values(payload=json.dumps(row))).rowcount:raise HTTPException(409,'Concurrent check')
    try:
        evidence=await collect(row['company'],row['region']);new=evidence['sources'];events=strategy.changes(row['snapshot'],new) if row['last_check'] else []
        row.update(snapshot=new,last_check=strategy.now(),state='checked',error=None)
    except Exception:
        events=[];row.update(state='failed',error='Evidence collection unavailable; previous snapshot retained.')
    row['next_check']=(datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(hours=row['interval_hours'])).isoformat()
    with engine.begin() as c:
        if c.execute(update(watchlist).where(watchlist.c.id==id).values(payload=json.dumps(row))).rowcount:
            for event in events:
                a={'id':str(uuid.uuid4()),'created':strategy.now(),'watch_id':id,'company':row['company'],**event};c.execute(insert(watch_alerts).values(id=a['id'],created=a['created'],payload=json.dumps(a)))
    return row

@app.post('/api/watchlist/{id}/check')
async def manual_watch(id:str):return await check_watch(id)

async def monitor_due():
    with engine.connect() as c: rows=c.execute(select(watchlist.c.owner_id,watchlist.c.payload).where(watchlist.c.owner_id.is_not(None))).all()
    for uid,payload in rows:
        row=json.loads(payload)
        if row['next_check']<=strategy.now():
            token=security.owner.set(uid)
            try:await check_watch(row['id'])
            except HTTPException:pass
            finally:security.owner.reset(token)
            break

@app.get('/api/alerts')
def alerts():return strategy.list_rows(engine,watch_alerts,100)

@app.get('/api/executive')
def executive():
    from sqlalchemy import func
    with engine.connect() as c:
        counts={name:c.execute(select(func.count()).select_from(t)).scalar_one() for name,t in [('reports',reports),('companies',companies),('agent_runs',agent_runs),('strategies',strategy_runs),('watchlist',watchlist),('alerts',watch_alerts)]}
    return {'counts':counts,'monitoring_enabled':os.getenv('ENABLE_MONITORING')=='1','usage':limits.usage(),'alerts':alerts()[:5]}

@app.get('/api/export/{kind}/{id}/{fmt}')
def export_saved(kind:Literal['research','strategy'],id:str,fmt:Literal['pdf','xlsx','csv']):
    if kind=='research':record=get_report(id)
    else:
        with engine.connect() as c: raw=c.execute(select(strategy_runs.c.payload).where(strategy_runs.c.id==id)).scalar_one_or_none()
        if raw is None:raise HTTPException(404,'Strategy not found')
        record=json.loads(raw)
    content,mime=exports.export(record,fmt)
    return Response(content,media_type=mime,headers={'Content-Disposition':f'attachment; filename="rivaliq-{kind}.{fmt}"'})

@app.get('/healthz', include_in_schema=False)
def health():
    from sqlalchemy import text
    try:
        with engine.connect() as c: c.execute(text('SELECT 1'))
    except Exception:
        raise HTTPException(503, 'Database unavailable') from None
    return {'status':'ok'}

app.mount('/', StaticFiles(directory=Path(__file__).resolve().parent.parent/'web',html=True),name='web')

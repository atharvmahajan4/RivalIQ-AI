"""Session authentication and tenant-scoped SQLAlchemy Core statements."""
import os, time, hashlib, hmac, secrets, re
from contextvars import ContextVar
from sqlalchemy import Table, Column, String, Integer, BigInteger, select, insert, delete, update, event, text, inspect
from sqlalchemy.sql.dml import Insert, Update, Delete
from sqlalchemy.sql.selectable import Select
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException
from starlette.responses import JSONResponse
from pydantic import BaseModel, Field
owner = ContextVar('rivaliq_owner', default=None)
COOKIE='rivaliq_session'

def scope(engine, tables):
    names={t.name for t in tables}
    @event.listens_for(engine,'before_execute',retval=True)
    def filter_rows(conn, stmt, multiparams, params, options):
        uid=owner.get()
        if uid is None:return stmt,multiparams,params
        if isinstance(stmt,Select):
            for t in stmt.get_final_froms():
                if getattr(t,'name',None) in names:stmt=stmt.where(t.c.owner_id==uid)
        elif isinstance(stmt,(Insert,Update,Delete)) and stmt.table.name in names:
            if isinstance(stmt,Insert):stmt=stmt.values(owner_id=uid)
            else:stmt=stmt.where(stmt.table.c.owner_id==uid)
        return stmt,multiparams,params

def migrate(engine, tables):
    # Legacy unowned rows remain quarantined; never assign them to a new user.
    with engine.begin() as c:
        for t in tables:
            if 'owner_id' not in {x['name'] for x in inspect(c).get_columns(t.name)}:
                c.execute(text(f'ALTER TABLE {t.name} ADD COLUMN owner_id VARCHAR(36)'))
            c.execute(text(f'CREATE INDEX IF NOT EXISTS ix_{t.name}_owner ON {t.name} (owner_id)'))

def password_hash(password, salt=None):
    salt=salt or secrets.token_hex(16)
    digest=hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=2**14,r=8,p=1,dklen=32)
    return salt+':'+digest.hex()

def verify_password(password, stored):
    try:return hmac.compare_digest(password_hash(password,stored.split(':')[0]),stored)
    except (ValueError,TypeError):return False

def token_hash(token):return hashlib.sha256(token.encode()).hexdigest()

class Credentials(BaseModel):
    email:str=Field(min_length=3,max_length=254)
    password:str=Field(min_length=12,max_length=128)

def install(app,engine,metadata):
    users=Table('auth_users',metadata,Column('id',String(36),primary_key=True),Column('email',String(254),unique=True,nullable=False),Column('password_hash',String(100),nullable=False))
    sessions=Table('auth_sessions',metadata,Column('digest',String(64),primary_key=True),Column('uid',String(36),nullable=False,index=True),Column('expires',BigInteger,nullable=False))
    rates=Table('auth_rate_windows',metadata,Column('key',String(128),primary_key=True),Column('window',BigInteger,primary_key=True),Column('count',Integer,nullable=False))
    metadata.create_all(engine)
    dummy=password_hash('not a real account password')
    def lookup(token):
        if not token or len(token)>100:return None
        with engine.connect() as c:return c.execute(select(users.c.id,users.c.email).join(sessions,sessions.c.uid==users.c.id).where(sessions.c.digest==token_hash(token),sessions.c.expires>int(time.time()))).mappings().first()
    def rate(key,cap,seconds):
        from sqlalchemy.dialects.sqlite import insert as si
        from sqlalchemy.dialects.postgresql import insert as pi
        window=int(time.time())//seconds
        with engine.begin() as c:
            stmt=(pi if engine.dialect.name=='postgresql' else si)(rates).values(key=key,window=window,count=0)
            c.execute(stmt.on_conflict_do_nothing(index_elements=['key','window']))
            return bool(c.execute(update(rates).where(rates.c.key==key,rates.c.window==window,rates.c.count<cap).values(count=rates.c.count+1)).rowcount)
    def session(uid,email):
        token=secrets.token_urlsafe(32);now=int(time.time())
        with engine.begin() as c:
            c.execute(delete(sessions).where(sessions.c.expires<=now))
            c.execute(insert(sessions).values(digest=token_hash(token),uid=uid,expires=now+86400))
        response=JSONResponse({'email':email,'id':uid})
        response.set_cookie(COOKIE,token,max_age=86400,httponly=True,samesite='strict',secure=os.getenv('COOKIE_SECURE','0')=='1',path='/')
        return response
    @app.middleware('http')
    async def protect(request,call_next):
        path=request.url.path; token=None
        if path.startswith('/api/'):
            ip=request.client.host if request.client else 'unknown'
            auth=path in ('/api/auth/login','/api/auth/signup')
            if request.method not in ('GET','HEAD','OPTIONS') and request.headers.get('x-rivaliq-request')!='1':return JSONResponse({'detail':'Missing CSRF protection header'},403)
            if auth:
                if not rate('auth:'+ip,int(os.getenv('AUTH_ATTEMPTS_PER_15_MIN','10')),900):return JSONResponse({'detail':'Too many authentication attempts'},429)
            else:
                user=lookup(request.cookies.get(COOKIE))
                if not user:return JSONResponse({'detail':'Sign in required'},401)
                if not rate('api:'+user['id'],int(os.getenv('USER_API_PER_MINUTE','120')),60):return JSONResponse({'detail':'Request limit reached'},429)
                request.state.user=dict(user);token=owner.set(user['id'])
        try:response=await call_next(request)
        finally:
            if token is not None:owner.reset(token)
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['X-Frame-Options']='DENY'
        response.headers['Referrer-Policy']='no-referrer'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'" if path not in ('/docs','/redoc') else "frame-ancestors 'none'"
        if path.startswith('/api/'):response.headers['Cache-Control']='no-store'
        return response
    @app.post('/api/auth/signup')
    def signup(req:Credentials):
        import uuid
        if os.getenv('ALLOW_SIGNUP','0')!='1':raise HTTPException(403,'Registration is disabled by the operator')
        email=req.email.strip().lower()
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):raise HTTPException(422,'Invalid email')
        uid=str(uuid.uuid4())
        try:
            with engine.begin() as c:c.execute(insert(users).values(id=uid,email=email,password_hash=password_hash(req.password)))
        except IntegrityError:raise HTTPException(409,'Account could not be created') from None
        return session(uid,email)
    @app.post('/api/auth/login')
    def login(req:Credentials):
        with engine.connect() as c:u=c.execute(select(users).where(users.c.email==req.email.strip().lower())).mappings().first()
        valid=verify_password(req.password,u['password_hash'] if u else dummy)
        if not u or not valid:raise HTTPException(401,'Invalid credentials')
        return session(u['id'],u['email'])
    @app.get('/api/auth/me')
    def me():
        with engine.connect() as c:return dict(c.execute(select(users.c.id,users.c.email).where(users.c.id==owner.get())).mappings().one())
    @app.post('/api/auth/logout')
    def logout(request: __import__('starlette.requests',fromlist=['Request']).Request):
        with engine.begin() as c:c.execute(delete(sessions).where(sessions.c.digest==token_hash(request.cookies[COOKIE])))
        response=JSONResponse({'signed_out':True});response.delete_cookie(COOKIE,path='/');return response

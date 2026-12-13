"""Local in-process API latency; no external calls or network load claims."""
import os,tempfile,time,statistics,json,platform
from pathlib import Path
os.environ['DATABASE_URL']='sqlite:///'+tempfile.mkdtemp(prefix='rivaliq-benchmark-')+'/db.sqlite'
os.environ['ALLOW_SIGNUP']='1';os.environ['USER_API_PER_MINUTE']='10000'
from fastapi.testclient import TestClient
from app.main import app
c=TestClient(app,headers={'X-RivalIQ-Request':'1'})
r=c.post('/api/auth/signup',json={'email':'benchmark@example.invalid','password':'benchmark-only-password'});r.raise_for_status()
results={}
for path in ['/api/status','/api/reports','/api/executive']:
    for _ in range(5):c.get(path).raise_for_status()
    times=[]
    for _ in range(100):
        start=time.perf_counter();c.get(path).raise_for_status();times.append((time.perf_counter()-start)*1000)
    results[path]={'requests':len(times),'median_ms':round(statistics.median(times),3),'p95_ms':round(sorted(times)[94],3)}
print(json.dumps({'method':'sequential FastAPI TestClient, empty SQLite database, 5 warmups per endpoint, no external network','python':platform.python_version(),'results':results},indent=2))

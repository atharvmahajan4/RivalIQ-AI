from fastapi.testclient import TestClient
from app.main import app

def test_public_health_and_private_reports():
    with TestClient(app) as c:
        assert c.get('/healthz').json()=={'status':'ok'}
        assert c.get('/api/reports').status_code==401
        assert c.get('/').status_code==200
        assert c.get('/app.js').status_code==200

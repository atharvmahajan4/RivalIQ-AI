import uuid
from fastapi.testclient import TestClient

def signed_client(app):
    c=TestClient(app,headers={'X-RivalIQ-Request':'1'})
    r=c.post('/api/auth/signup',json={'email':uuid.uuid4().hex+'@example.invalid','password':'test-password-12345'})
    assert r.status_code==200,r.text
    return c

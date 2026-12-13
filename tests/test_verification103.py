import asyncio
import json
import httpx
import pytest
from app import verification as v, agents


def envelope(*parts, finish='STOP'):
    return {'candidates':[{'finishReason':finish,'content':{'parts':list(parts)}}]}


def test_placeholder_and_duplicate_claims():
    report={'company':'Tesla','summary':'No evidence-linked summary available.', 'competitors':[{'name':'BYD Company','reason':'Direct competitor in the electric vehicle market, noted for rapid growth and affordability.','source_ids':[7]}], 'competitive_analysis':{'strengths':[{'text':'Tesla maintains competitive advantages through its brand, infrastructure, and vertical integration.','source_ids':[7]},{'text':'Tesla maintains competitive advantages through its brand, infrastructure, and vertical integration.','source_ids':[8]}]}}
    claims=v.extract(report)
    assert len(claims)==2 and all('No evidence-linked' not in c['text'] for c in claims)
    assert next(c for c in claims if c['text'].startswith('Tesla maintains'))['citation_ids']==[7,8]

@pytest.mark.parametrize('text', ['[{"id":1}]','```json\n{"assessments":[{"id":1}]}\n```'])
def test_structured_variants(text):
    assert v.parse_assessments(envelope({'thought':True,'text':'not JSON'},{'text':text,'thoughtSignature':'opaque'}))==[{'id':1}]

@pytest.mark.parametrize('payload,code', [(envelope({'text':'{"assessments":null}'}),'missing-assessments-array'),(envelope({'text':'{"assessments":[]}' }),'empty-assessments-array'),(envelope({'text':'{"assessments":['},finish='MAX_TOKENS'),'output-truncated'),(envelope({'text':'secret-invalid-json'}),'invalid-json'),({'candidates':[]},'no-candidates')])
def test_sanitized_parse_errors(payload,code):
    with pytest.raises(v.VerificationResponseError) as error:v.parse_assessments(payload)
    assert code in v.diagnostics(error.value) and 'secret-invalid-json' not in v.diagnostics(error.value)


def test_structured_request_and_multipart(monkeypatch):
    monkeypatch.setenv('GEMINI_API_KEY','test-only')
    def handler(req):
        body=json.loads(req.content); assert body['generationConfig']['responseSchema']['required']==['assessments']
        return httpx.Response(200,json=envelope({'thought':True,'text':'hidden'}, {'text':'{"assessments":['},{'text':'{"id":1}]}'}))
    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:assert await v.judge(client,'claim',[])==[{'id':1}]
    asyncio.run(run())


def test_dedupe_search(monkeypatch):
    monkeypatch.setenv('TAVILY_API_KEY','fixture');monkeypatch.delenv('BRAVE_API_KEY',raising=False)
    async def search(*args):
        return [{'url':u,'excerpt':'source'} for u in ['https://www.cnbc.com/amp/story.html','https://www.cnbc.com/story.html','https://www.onedayadvisor.com/story.html?m=0','https://www.onedayadvisor.com/story.html','https://www.onedayadvisor.com/different.html?article=2']]
    monkeypatch.setattr(v,'tavily',search)
    rows,_=asyncio.run(v.fresh_search(None,'claim','Tesla',set()))
    assert len(rows)==3 and [r['id'] for r in rows]==[1,2,3]


def test_retry_reuses_evidence_and_assessments(monkeypatch):
    report={'company':'Tesla','summary':'Claim one. Claim two.','sources':[]}
    row={'id':1,'url':'https://other.invalid/a','domain':'other.invalid','excerpt':'exact evidence'}
    saved={'claims':[{'text':'Claim one.','citation_ids':[],'sources':[row],'assessments':[],'error':'Invalid or unexpected provider response (ValueError).'}, {'text':'Claim two.','citation_ids':[],'sources':[row],'assessments':[{'id':1,'stance':'supports','quote':'exact evidence'}]}]}
    calls=[]; snapshots=[]
    async def no_search(*args):raise AssertionError('saved search should be reused')
    async def judge(client,claim,rows):calls.append(claim);return [{'id':1,'stance':'supports','quote':'exact evidence'}]
    monkeypatch.setattr(v,'fresh_search',no_search);monkeypatch.setattr(v,'judge',judge)
    result=asyncio.run(v.verify_claims(None,report,previous=saved,checkpoint=snapshots.append))
    assert calls==['Claim one.'] and len(snapshots)==2
    assert all(c['status']=='partially supported' for c in result['claims'])
    old=agents.new_run('fixture','Tesla','Worldwide');old['status']='partial'
    for n in agents.PLAN:old['agents'][n]['status']='completed';old['outputs'][n]={'saved':n}
    old['agents']['verification']['status']='unavailable';old['outputs']['verification']=saved
    retry=agents.prepare_retry(old)
    assert retry['outputs']['verification']==saved and retry['agents']['competitor']['status']=='completed'
    assert retry['agents']['verification']['status']=='queued' and retry['agents']['report']['status']=='queued'
    old['agents']['competitor']['status']='failed';assert 'verification' not in agents.prepare_retry(old)['outputs']

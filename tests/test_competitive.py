from app.competitive import normalize
from app.verification import extract

S=[{'id':1,'url':'https://example.invalid/a','excerpt':'Both businesses offer enterprise software products.'}]
E=[{'source_id':1,'quote':'Both businesses offer enterprise software products.'}]
F={'text':'Overlap in enterprise software','evidence':E}
def test_evidence_scoring():
    r=normalize({'summary':F,'competitors':[{'name':'Fixture','reason':'Overlap','evidence':E,'type':'direct','scope':'global','classification_basis':F,'dimensions':{'product':F,'customer':{'text':'unsupported','evidence':[]}},'relevance_score':99}], 'strengths':[F]},S)
    c=r['competitors'][0];assert c['relevance_score']==1 and c['relevance_max']==4 and c['dimensions']['customer'] is None
    assert r['competitive_analysis']['strengths'][0]['source_ids']==[1]
    assert any('Overlap' in x['text'] for x in extract({'company':'Target',**r}))
def test_bad_citation_and_quote():
    bad={'text':'Unsupported','evidence':[{'source_id':1,'quote':'invented quotation'}]}
    r=normalize({'summary':bad,'competitors':[{'name':'Fixture','reason':'Unsupported','evidence':bad['evidence']}],'threats':[bad]},S)
    assert not r['competitors'] and not r['competitive_analysis']['threats'] and r['summary_evidence'] is None

def test_unknown_classification_and_duplicates():
    c={'name':'Fixture','reason':'Overlap','evidence':E,'type':'direct','scope':'global'}
    r=normalize({'competitors':[c,c]},S)
    assert len(r['competitors'])==1 and r['competitors'][0]['scope']=='unknown' and r['competitors'][0]['relevance_score']==0

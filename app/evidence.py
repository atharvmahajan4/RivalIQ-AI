"""Bounded public search adapters. No arbitrary URL fetching or fabricated records."""
from app.limits import budget_hook
import asyncio
import os
import re
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit
import httpx

class EvidenceUnavailable(Exception): pass

TOPICS = {'company': 'official company website products services', 'competitors': 'direct competitors alternatives', 'news': 'latest company news announcements', 'finance': 'annual report financial statements revenue funding'}

def normalize_url(value):
    try:
        p = urlsplit(str(value))
        if p.scheme not in ('http','https') or not p.hostname or p.username or p.password: return None
        return urlunsplit((p.scheme, p.netloc.lower(), p.path or '/', p.query, ''))
    except ValueError: return None

async def tavily(client, query, topic):
    r = await client.post('https://api.tavily.com/search', headers={'Authorization':'Bearer '+os.environ['TAVILY_API_KEY']}, json={'query':query,'search_depth':'basic','max_results':5, 'topic':'news' if topic=='news' else 'general'})
    r.raise_for_status()
    return [{'url':x.get('url'),'title':x.get('title'),'excerpt':x.get('content'),'published_at':x.get('published_date')} for x in r.json().get('results',[])]

async def brave(client, query, topic):
    endpoint = 'news' if topic=='news' else 'web'
    r = await client.get(f'https://api.search.brave.com/res/v1/{endpoint}/search', headers={'X-Subscription-Token':os.environ['BRAVE_API_KEY'],'Accept':'application/json'}, params={'q':query,'count':5})
    r.raise_for_status()
    data=r.json(); rows=data.get('results',[]) if endpoint=='news' else data.get('web',{}).get('results',[])
    return [{'url':x.get('url'),'title':x.get('title'),'excerpt':x.get('description'),'published_at':x.get('page_age')} for x in rows]

async def sec(client, company):
    # Official US issuer ticker registry; exact ticker or normalized name only.
    agent=os.getenv('SEC_USER_AGENT','').strip()
    if not agent: return []
    r=await client.get('https://www.sec.gov/files/company_tickers.json',headers={'User-Agent':agent}); r.raise_for_status()
    from app.issuer import resolve
    x=resolve(company,r.json())
    if not x: return []
    cik=str(int(x['cik_str'])).zfill(10)
    r=await client.get(f'https://data.sec.gov/submissions/CIK{cik}.json',headers={'User-Agent':agent}); r.raise_for_status()
    data=r.json(); recent=data.get('filings',{}).get('recent',{}); out=[]
    for form,date,accession,doc in zip(*(recent.get(k,[]) for k in ('form','filingDate','accessionNumber','primaryDocument'))):
        if form not in ('10-K','10-Q','20-F','40-F','6-K','8-K'): continue
        if not re.fullmatch(r'[\w.-]+',doc) or not re.fullmatch(r'[\d-]+',accession): continue
        out.append({'title':f'{data.get("name",x["title"])} — {form}','url':f'https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace("-","")}/{doc}','excerpt':f'SEC filing metadata: {form}, filed {date}. Financial figures require reading the filing.','published_at':date,'provider':'SEC EDGAR','categories':['finance'],'provenance':'official registry metadata'})
        if len(out)>=5: break
    return out

async def collect(company, region):
    providers=[(name,fn) for name,key,fn in [('Tavily','TAVILY_API_KEY',tavily),('Brave','BRAVE_API_KEY',brave)] if os.getenv(key)]
    stamp=datetime.now(timezone.utc).isoformat()
    async with httpx.AsyncClient(event_hooks={"request":[budget_hook]},timeout=12, follow_redirects=False) as client:
        async def branch(topic, suffix):
            attempts=[]
            for name,fn in providers:
                try:
                    rows=await fn(client,f'{company} {suffix} {region}',topic)
                    rows=[{**x,'provider':name,'categories':[topic],'provenance':'search result snippet'} for x in rows if normalize_url(x.get('url'))]
                    attempts.append({'provider':name,'status':'returned' if rows else 'empty'})
                    if rows: return rows,attempts
                except (httpx.HTTPError,ValueError,TypeError,KeyError,AttributeError): attempts.append({'provider':name,'status':'failed'})
            return [],attempts
        async def sec_branch():
            if not os.getenv('SEC_USER_AGENT'): return [],[]
            try:
                rows=await sec(client,company); return rows,[{'provider':'SEC EDGAR','status':'returned' if rows else 'no exact match or filings'}]
            except (httpx.HTTPError,ValueError,TypeError,KeyError,AttributeError): return [],[{'provider':'SEC EDGAR','status':'failed'}]
        results=await asyncio.gather(*(branch(k,v) for k,v in TOPICS.items()),sec_branch())
    sources={}; attempts={}; missing=[]
    for topic,(rows,log) in zip([*TOPICS,'sec'],results):
        attempts[topic]=log
        for x in rows:
            url=normalize_url(x.get('url'))
            if not url: continue
            if url in sources:
                old=sources[url]; old['categories']=sorted(set(old['categories']+x['categories'])); old['providers']=sorted(set(old['providers']+[x['provider']]))
                continue
            sources[url]={'id':len(sources)+1,'url':url,'title':str(x.get('title') or url)[:300],'excerpt':str(x.get('excerpt') or '')[:1600],'published_at':str(x['published_at'])[:100] if x.get('published_at') else None,'retrieved_at':stamp,'domain':urlsplit(url).hostname,'categories':x['categories'],'providers':[x['provider']],'provenance':x['provenance']}
    for k in TOPICS:
        if not any(k in x['categories'] for x in sources.values()): missing.append(k)
    if not sources: raise EvidenceUnavailable('No accessible evidence returned. Configure a search provider or check quota and connectivity.')
    return {'sources':list(sources.values()),'attempts':attempts,'missing_categories':missing,'retrieved_at':stamp,'limitations':['Search snippets are not independently verified facts. Official website candidates require identity confirmation. Filing metadata is not extracted financial metrics. Publication dates may be unavailable.']}

"""Resolve exact ticker/legal name first; unique legal-suffix-stripped names second."""
import re

def norm(value): return re.sub(r'[^a-z0-9]','',str(value).lower())

def short(value):
    words=re.findall(r'[a-z0-9]+',str(value).lower())
    while len(words)>1 and words[-1] in {'inc','incorporated','corp','corporation','company','co','limited','ltd','plc','llc'}: words.pop()
    return ''.join(words)

def resolve(company, registry):
    q=norm(company)
    if not q:return None
    rows=[x for x in registry.values() if isinstance(x,dict) and x.get('cik_str') is not None]
    matches=[x for x in rows if q in (norm(x.get('ticker','')),norm(x.get('title','')))]
    if not matches: matches=[x for x in rows if short(company)==short(x.get('title','')) and short(company)]
    return matches[0] if matches and len({int(x['cik_str']) for x in matches})==1 else None

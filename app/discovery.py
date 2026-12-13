"""Public legal-entity discovery. No generated or seeded company records."""
from app.limits import budget_hook
import re
import httpx

BASE = 'https://api.gleif.org/api/v1/lei-records'

async def discover(query, country, page):
    params = {'filter[entity.legalName]': query, 'page[number]': page, 'page[size]': 20}
    if country:
        params['filter[entity.legalAddress.country]'] = country
    async with httpx.AsyncClient(event_hooks={"request":[budget_hook]},timeout=15) as client:
        response = await client.get(BASE, params=params, headers={'Accept':'application/vnd.api+json'})
        response.raise_for_status()
        payload = response.json()
    records = []
    for item in payload['data']:
        a = item['attributes']; entity = a['entity']; addr = entity.get('legalAddress') or {}
        lei = a.get('lei') or item.get('id', '')
        name = (entity.get('legalName') or {}).get('name')
        if not name or not re.fullmatch(r'[A-Z0-9]{20}', lei): continue
        if country and addr.get('country') != country: continue
        records.append({'lei':lei, 'name':name, 'country':addr.get('country'), 'city':addr.get('city'), 'jurisdiction':entity.get('jurisdiction'), 'entity_status':entity.get('status'), 'registration_status':(a.get('registration') or {}).get('status'), 'source_url':BASE+'/'+lei, 'source':'GLEIF'})
    pagination = (payload.get('meta') or {}).get('pagination') or {}
    return {'records':records, 'page':page, 'has_next':bool((payload.get('links') or {}).get('next')) or page < (pagination.get('lastPage') or 0), 'total':pagination.get('total'), 'source':'GLEIF', 'scope':'Legal entities with LEI records; not every company or brand has an LEI.'}

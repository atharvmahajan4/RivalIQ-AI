"""Safe provider diagnostics: never expose URL paths, query strings or response bodies."""
import httpx
from app.limits import BudgetExceeded

def describe(exc):
    if isinstance(exc,BudgetExceeded): return 'Local daily provider request budget exhausted.'
    if isinstance(exc,httpx.HTTPStatusError):
        host=exc.request.url.host
        provider={'generativelanguage.googleapis.com':'Gemini','api.tavily.com':'Tavily','api.search.brave.com':'Brave','www.sec.gov':'SEC','data.sec.gov':'SEC'}.get(host,'External provider')
        code=exc.response.status_code
        hint={400:'invalid request or model settings',401:'credentials rejected',403:'access denied',404:'model or endpoint unavailable',429:'provider quota or rate limit reached',503:'temporarily unavailable'}.get(code,'request failed')
        return f'{provider} HTTP {code}: {hint}.'
    if isinstance(exc,(httpx.TimeoutException,TimeoutError)): return 'Provider or agent request timed out.'
    if isinstance(exc,httpx.HTTPError): return 'Provider network request failed.'
    return f'Invalid or unexpected provider response ({type(exc).__name__}).'

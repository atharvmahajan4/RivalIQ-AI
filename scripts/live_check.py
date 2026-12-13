"""Opt-in live integration check. Uses real credentials and consumes provider quota."""
import os, asyncio
import httpx
from dotenv import load_dotenv
load_dotenv()
async def main():
    if os.getenv('RUN_LIVE_CHECK')!='1': raise SystemExit('Set RUN_LIVE_CHECK=1 to allow billable calls.')
    from app.discovery import discover
    from app import main
    print('Database:', main.engine.dialect.name)
    print('GLEIF:', len((await discover('Microsoft','US',1)).get('records',[])), 'records (see registry response schema)')
    if not os.getenv('GEMINI_API_KEY') or not any(os.getenv(k) for k in ['TAVILY_API_KEY','BRAVE_API_KEY']): raise SystemExit('Missing Gemini/search credentials')
    result=await main.orchestrate('Microsoft','Worldwide')
    assert result['sources'], 'No sources returned'
    print('Live research returned',len(result['sources']),'sources; factual accuracy requires review.')
if __name__=='__main__': asyncio.run(main())

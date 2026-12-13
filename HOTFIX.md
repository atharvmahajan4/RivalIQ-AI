# RivalIQ AI v1.0.1
- Accept one-letter ticker symbols in research and comparison inputs; SEC issuer resolver uses exact ticker/name then a unique legal-suffix-stripped match. Ambiguous matches remain unavailable.
- Validate verification assessment arrays and claim fields; preserve unverified outcomes and sanitized diagnostics for malformed responses. The original laptop TypeError payload was not captured, so the exact incident is not reproduced.
- Surface provider HTTP status and local budget exhaustion without exposing response bodies, keys or URLs. Avoid retrying local budget exhaustion. Other provider failures can still happen.
- Render chatbot headings, lists, bold and inline code through DOM text nodes; raw HTML and Markdown links remain literal. No new frontend dependency.
- Default generation model updated to gemini-3.5-flash-lite based on the successful laptop test. Existing .env is not overwritten; embedding model and database schema unchanged.
- 45 Python tests passed locally (39 prior + 6 new), JavaScript syntax and mocked DOM smoke test passed. Tests use controlled responses, not live API calls. Windows, full browser, cloud infrastructure and live agent rerun still need testing.

After updating, stop/start Uvicorn and hard-refresh the browser. First test TSLA, F in Competitor Analytics; then verify the existing Tesla report using its verification button, then run TSLA in Agent Control Room if quota allows. Inspect actual outcomes; no evidence must not be labeled verified. Keep the current .env and database. Do not raise limits or enable billing simply to force a successful run.

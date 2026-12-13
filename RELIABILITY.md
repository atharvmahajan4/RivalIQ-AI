# RivalIQ AI v1.0.2 reliability update

- Gemini generation calls use up to three attempts per model, with 1s/2s backoff for transient HTTP errors and network failures. Retry-After is honored up to 15 seconds; longer requests stop rather than retry immediately. On eligible failure, discover supported stable Flash models using the account's model catalog, and try at most one alternate (Flash Lite by default). Explicit GEMINI_FALLBACK_MODELS can allow other stable Flash models. No guarantee of free quota or availability. Set GEMINI_ENABLE_FALLBACK=0 to disable model fallback. Embedding model is intentionally unchanged to preserve vector compatibility.
- All generation and discovery attempts use the original HTTP client's budget and telemetry hooks. Do not increase provider limits automatically. Retry caps are per generation call, with the existing overall agent timeout also applicable. No attempt to bypass provider restrictions.
- Retry unfinished agents in Agent Control Room resumes the same saved run, retaining valid completed outputs and rerunning unfinished agents plus affected downstream dependencies (including the final report). Prior execution events and observed provider usage are retained. Agent-boundary checkpoints are persisted in the existing database. Interrupted runs can be resumed manually after restarting the server; no automatic rebilling. A crash during a provider call can require that call to be repeated. Single-worker deployment only.
- Search failures expose sanitized diagnostics; model attempt counts appear in the run panel. A completed agent can still contain no validated findings; inspect its output. Not a guarantee of nine successful agents or factual accuracy.

## Windows installation
Stop the running server. Extract the update ZIP into a fresh separate folder, not over the previous updater. Run UPDATE_WINDOWS.bat and enter the existing project folder path. The updater checks source hashes and backs up modified source files. The existing .env, database and .venv are not included in the payload. No dependencies changed. Restart with:

    .venv\Scripts\python.exe -m uvicorn app.main:app --env-file .env

Refresh the browser with Ctrl+F5. In Agent Control Room inspect the most recent partial Tesla run, then click Retry unfinished agents once. Do not run a new nine-agent job unnecessarily. Check remaining provider budget first. If the provider remains unavailable, do not repeatedly retry or enable billing merely for testing.

## Verification
51 pytest cases passed locally (45 prior plus 6 new test cases), JavaScript syntax check and mock DOM Markdown smoke test passed. HTTP cases use controlled responses, not live Gemini calls. Browser, Windows batch execution, cloud and PostgreSQL testing not performed in this environment.

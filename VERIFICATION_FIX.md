# RivalIQ AI v1.0.3 verification update

The supplied laptop diagnostics showed successful Tavily searches, three unverified claims with empty assessments and generic ValueError messages, and nine unchecked claims. The first attempted claim was a missing-summary placeholder. The raw Gemini response was not supplied, so its precise failure mode cannot be established.

Changes:
- Request a typed Gemini JSON response schema. Parse joined non-thought text parts, a JSON object or bare array, and optional JSON code fences. Reject missing, empty, malformed, blocked, or truncated responses with fixed diagnostic codes. No raw provider bodies, credentials, or exception strings are exposed by this parser.
- Skip known missing-data placeholders; deduplicate identical claims and merge their citation IDs.
- Deduplicate common AMP/mobile/tracking variants of source URLs while retaining original citation URLs. This is heuristic, not publisher ownership or full-content deduplication.
- Validate source IDs, stance values and exact evidence quotes before adjudication. Invalid or unavailable evidence never earns a positive verdict.
- Retry an unfinished verification agent using matching stored claim evidence and valid prior assessments; persist results after each selected claim. Invalidate verification checkpoints if the competitor report must be rebuilt. The strategy and report agents are regenerated because they depend on verification; other completed agents are reused. Partial verification with any claim errors remains retryable. The agent still checks at most three claims per run; the standalone report verification checks up to six. Unchecked claims are not verified.

Windows: stop the server with Ctrl+C. Extract the v1.0.3 Windows update ZIP to a NEW separate folder. Run UPDATE_WINDOWS.bat and select the existing v1.0.2 project directory. The source-only updater checks file hashes and backs up replaced files; it never overwrites .env, the database or .venv. Restart in the original project terminal:

    .venv\Scripts\python.exe -m uvicorn app.main:app --env-file .env

Refresh the browser with Ctrl+F5. In Agent Control Room inspect the latest partial Tesla run and click Retry verification (reuse evidence), or Retry unfinished agents. Do not launch an entirely new run. Check the Verification card and its Inspect output. If a failure remains, share the sanitized diagnostic code, not API keys. Check provider quota before retrying. No billing or quota increase is needed for installation.

Tests use synthetic provider replies reproducing plausible ValueError conditions and claim/URL patterns from the supplied diagnostics. The exact original Gemini reply was unavailable. Live schema support and actual provider outcomes, Windows batch execution, and browser interactions remain unverified in this environment. Existing database schema is unchanged. No live API requests were made in this update.

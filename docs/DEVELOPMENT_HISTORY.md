# RivalIQ AI · Level 01

A runnable competitive intelligence foundation for a placement portfolio. Search any company and region using public web evidence, generate AI synthesis, save reports and export JSON. No bundled company dataset or runtime demo results.

## Run on Windows (PowerShell)

Install Python 3.12+ first. Open this directory in VS Code, then use its terminal:

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
.venv\Scripts\python.exe -m uvicorn app.main:app --env-file .env --reload
```

Open http://127.0.0.1:8000. You can open the UI without keys, but research requires your own Tavily and Gemini keys. Obtain them at https://app.tavily.com/ and https://aistudio.google.com/apikey. Enter them into `.env` locally; never upload or share this file. The model name is configurable; use a model available in your account. Free quotas and regional availability vary.

Linux/macOS: create the venv with `python3 -m venv .venv`, use `.venv/bin/python` instead of the Windows executable, and `cp .env.example .env`.

## Architecture

Browser (HTML/CSS/JS) → FastAPI → asynchronous Python orchestrator → two concurrent Tavily searches → Gemini evidence synthesis → SQLAlchemy → SQLite locally or PostgreSQL via DATABASE_URL.

The initial orchestrator is a deterministic pipeline, not yet a full autonomous multi-agent or LangGraph system. Planned agents include finance, pricing, news, reviews, verification, strategy and report generation. React/TypeScript migration is deferred because package downloads were unavailable in the build environment. This is a single-user development build; the report API has no login or tenant isolation. Do not expose it publicly with real credentials until authentication, rate limiting and spending controls are implemented. The database defaults to SQLite for zero-cost local development; PostgreSQL connection support is included but not integration-tested. No real provider calls were tested because credentials and outbound access were unavailable. The AI checks citation IDs for competitors but not factual entailment; source-backed output is not independent verification.

## Tests

`python -m pip install pytest` then `python -m pytest -q` (run from this folder). Tests use a temporary-style local test database and a mocked research result only in the test suite; runtime uses actual providers or explicit errors. `node --check web/app.js` checks frontend syntax. API docs at `/docs`.

## Docker (local only until secured)

`docker build -t rivaliq .` then `docker run --rm -p 127.0.0.1:8000:8000 --env-file .env rivaliq`. SQLite data inside this disposable container is lost on removal; configure PostgreSQL for persistent cloud data. Docker build and GitHub Actions workflow are provided but not executed in this environment.

## Next milestone

Implement authenticated PostgreSQL cloud storage and verify live searches with actual API keys; introduce typed independent agents and a workflow state machine, evidence verification, rate limits, and evaluation. Only then publish a public portfolio URL. Avoid claiming a capability on a CV until tested.

## Premium UI revision
Responsive charcoal and violet research workspace, real recent-report list, quick search presets, theme persistence, and conceptual network artwork. Browser smoke tests were attempted but local navigation was blocked by the environment. Live providers remain untested.

## Level 2 — Company explorer (v0.2.0)

Open **Company explorer** from the sidebar. Enter a legal name and optionally choose the registered country. This calls the public GLEIF LEI registry directly from the backend; no Gemini or Tavily key is needed for this lookup. Each page displays up to 20 records with legal name, location, LEI, entity and registration status, registry source and retrieval timestamp. Recently discovered records are upserted by LEI into SQLite or PostgreSQL. The Research company button pre-fills the original research desk, which still requires Gemini and Tavily credentials.

Endpoints: `GET /api/companies?q=Toyota&country=JP&page=1`, `GET /api/companies/saved`. Registry coverage is restricted to entities with LEIs, not every business; a legal entity is not necessarily a commercial company. The country filter refers to the registered address, not market presence. No runtime seed or fallback demo records are supplied. Provider failure returns HTTP 502. Official reference: https://www.gleif.org/en/lei-data/gleif-api/ . Live provider calls could not be verified in the build environment because DNS resolution failed. Tests use synthetic fixtures only. Browser interaction and PostgreSQL deployment still require verification. Local single-user use only; authentication and rate limits are not yet implemented.

## Level 3: Evidence desk
Configure `TAVILY_API_KEY` or `BRAVE_API_KEY` (or both for fallback). Optional `SEC_USER_AGENT` must identify your app and a real contact email. SEC only matches an exact issuer name or ticker and returns filing metadata, not financial metrics. Evidence collection works without Gemini. The research desk uses the same evidence pipeline with Gemini synthesis. Four parallel search categories collect company website candidates, competitors, news and finance; failed or empty Tavily results fall back to Brave if configured. URLs are normalized and deduplicated, with provider, category and retrieval timestamps. No arbitrary websites are fetched by the backend. Search snippets are not verified claims; identity checks and full-text financial extraction are future work. Saved runs are persisted and exportable. Provider calls consume quota; this is still a single-user development application, not safe for unrestricted public deployment.

### Level 3.1 — Claim verification
Open a saved or newly generated research report and choose **Run independent verification**. Requires Gemini plus Tavily or Brave. Each run checks at most six sentence/competitor candidates using fresh searches excluding domains cited in the original report. The model labels evidence snippets and must quote exact text; invalid IDs/quotes are discarded. Two distinct domains are required for corroborated/contradicted status; conflicting evidence is surfaced separately. This is not definitive fact-checking: snippets can omit context and domains may share ownership. No numeric confidence scores. Results are stored separately and loaded with the report; report deletion removes associated runs. Public deployment still requires authentication and rate limiting.

## Level 4 — competitive intelligence (0.4.0)
Run research from the existing Research desk. Reports now include direct/indirect and global/regional/local classifications (unknown where unsupported), SWOT, business model and positioning, with expandable verbatim snippet citations. The relevance score is a count of four evidence-linked dimensions: product, customer, geography and substitution. Missing evidence is not evidence of absence. This is not a confidence score or market share. Quotes and IDs are validated mechanically; entailment is model-assessed. The existing verification button checks up to six claims, including advanced findings, via fresh searches; it does not certify the complete report. Older reports remain readable. No additional keys are required beyond the existing Gemini and search provider configuration. Local tests use fixtures; live API, browser and PostgreSQL integration remain unverified.

## Level 5: competitor analytics
Open Competitor analytics and enter 2–4 distinct names or exact SEC tickers. Configure SEC_USER_AGENT with a real application contact for reported annual XBRL facts; no SEC API key needed. Supported tags include common US GAAP and IFRS revenue and profit concepts, not all issuers. Historical period-end FX uses Frankfurter v1, and unsupported conversions remain unavailable. Compare only identical start/end dates in the chart. Growth is calculated in original currency from adjacent annual periods with matching concept and positive prior denominator. Period-end FX is illustrative rather than accounting translation. Search provider and Gemini credentials enable evidence-linked pricing and review interpretation, not representative sentiment scores. Raw search snippets remain accessible. Saved comparisons and JSON export are available. No market share figures are estimated. Provider requests may take time and incur quota usage. Local single-user only; authentication and spending limits remain necessary before public deployment.

## Level 6 — Agent control room (v0.6.0)

Open Agent control room in the sidebar. Enter an exact company name or ticker and region, then launch a run. Gemini and at least one of Tavily/Brave are required; SEC_USER_AGENT enables official financial facts for supported issuers. The prior research, verification and comparison pages remain available.

Nine specialized workers execute a dependency graph: company, news, finance, pricing and sentiment can start independently; competitor consumes company evidence; verification consumes competitor findings; strategy receives upstream results; report composes a section manifest. Shared outputs are inspectable and persisted to the agent_runs table. Workers are bounded to three concurrent executions per run, two attempts for uncaught transient HTTP/timeouts, and three verification claims. Search fallbacks also occur inside adapters. Some adapters deliberately return empty findings rather than raising; completed means execution ended, not that evidence was sufficient. This is deterministic Python asyncio orchestration, not LangGraph or autonomous LLM planning. Retrieval and reporting workers use deterministic tools; Gemini handles analytical workers.

POST /api/agents returns a run ID; GET /api/agents/{id} retrieves snapshots; GET /api/agents lists recent runs. The dashboard polls active runs and shows actual timestamps, attempts, durations, outputs, and HTTP request/response/error counts from instrumented clients. Gemini token totals are only summed where the provider returns usage metadata. These are not billing estimates. Snapshots update at agent transitions, not every network event.

Development limitations: FastAPI in-process background tasks are not durable jobs; process restarts can leave a run queued/running. No global rate limiter, authentication, cancellation or multi-worker recovery yet. Do not expose publicly without security and budget controls. API keys stay server-side. Live provider, PostgreSQL and interactive browser tests require separate verification. Test fixtures are never runtime data.

## Level 7 — Semantic intelligence and infrastructure
- Knowledge library indexes up to 12 evidence snippets per saved research report using Gemini embeddings (768 dimensions); duplicate content/URL pairs are skipped. Ask questions in ten supported language choices. Retrieval uses cosine similarity, not confidence; answers are AI-generated from retrieved snippets and citations require review.
- Agent control room accepts multilingual query hints in addition to existing regional market query. It is not full UI translation or guaranteed local-language coverage.
- Optional PostgreSQL pgvector HNSW index: set ENABLE_PGVECTOR=1 before first indexing; database role must be allowed to create extension or extension must be provisioned. Existing SQLite vectors are not automatically migrated. With pgvector disabled, bounded local scan of up to 5000 documents.
- Optional REDIS_URL enables five-minute successful agent search caching. Cache failures fall back to provider. Concurrent cache misses can duplicate calls.
- Daily request reservation counter shared via database (UTC), default 200, including attempted external HTTP requests through application clients, not a monetary spending cap.
- Agent job rows survive restarts while queued; startup polling claims queued jobs atomically. Running jobs interrupted by a hard crash require manual recovery; do not reset jobs while a worker is still active. Graceful shutdown marks interrupted jobs. Single-user development only; not safe for public access yet.
- No live provider, Redis, PostgreSQL or browser verification claimed. Tests use fixtures. No benchmark claims.

## Level 8 — Strategy & monitoring

Strategy Studio generates evidence-linked hypotheses from saved research, including market gaps, actions and validation plans. It rejects quotes not present in the supplied snippets. These are hypotheses, not proven market demand. Knowledge Library remains the RAG question-answer interface. Executive Intelligence shows actual database counts and request reservations.

Watchlists support manual checks and optional scheduled checks (`ENABLE_MONITORING=1`, default off). The first successful check establishes a baseline; later checks report new URLs and changed snippets. These are retrieval signals, not verified events. Failures retain the last successful snapshot. Alerts are in-app only. The scheduler runs while the server is running, checks one due item per minute, and is not a hosted continuous monitoring service. Existing daily provider request limits apply. Use one application worker for this development build; authentication and multi-user isolation remain pending.

PDF, XLSX and CSV downloads are available for saved research and strategy reports. Exports use source links and limitations, with spreadsheet formula injection protection. PDF uses standard fonts (non-Latin scripts may not render correctly). Excel uses wrapped text, not an analytics workbook. Run `pip install -r requirements.txt` for export dependencies. No API keys or real live data included in the archive. Live provider, cloud and browser verification remain pending.

## Level 9 — secure workspace (0.9.0)

Set `ALLOW_SIGNUP=1` temporarily, launch the server with the existing setup instructions, and create an account with a password of at least 12 characters. Disable signup afterward for a private portfolio installation. Set `COOKIE_SECURE=1` behind HTTPS. Do not expose the local HTTP deployment to the internet. Sessions expire after 24 hours; logout revokes the stored token. Passwords use salted scrypt, session tokens are random and stored as SHA-256 digests. Mutations require a same-origin custom request header. Rate limiting is database-backed fixed-window, per IP for authentication and per account for API access. Behind a proxy, configure trusted proxy forwarding correctly. Global and per-account daily outbound request reservations and model output caps reduce expenditure but do not guarantee a monetary budget; set provider billing limits separately.

Migration: back up the database before upgrading. Startup adds indexed owner columns to existing tables, leaving legacy rows unowned and inaccessible to users. No automatic legacy data transfer occurs; use an offline administrator migration after verifying ownership. New tables store accounts, sessions and rate windows. Public registry and semantic keys are namespaced by account. SQLAlchemy Core statements in current tenant tables are scoped using a request ContextVar; raw pgvector retrieval has an explicit owner predicate. This is application-level isolation, not database row-level security. Future raw queries and joins must be reviewed individually. Background agent and monitoring tasks restore account context. Startup marks running jobs interrupted; a user can explicitly restart from the agent history, creating a new billable run. Run exactly one application worker: startup recovery is not safe with multiple workers. Queued jobs persist; interrupted jobs do not resume from checkpoints.

Security hardening includes restrictive CSP, frame protection, safe link handling, parameterized SQL, untrusted-evidence prompts and output limits. Prompt injection is mitigated, not eliminated. No external penetration test, browser E2E, live provider run, PostgreSQL/pgvector/Redis integration test, or production load test was performed. Authentication has no email verification, password reset or MFA yet. Fixed windows allow boundary bursts and rate records require periodic cleanup. Local benchmark results are in `benchmarks/results.json`; reproduce with `PYTHONPATH=. python benchmarks/local_api.py` on Linux/macOS or `python -m benchmarks.local_api` from project root. Regression tests use isolated temporary SQLite databases and mocked provider responses; no test records ship in the runtime database.

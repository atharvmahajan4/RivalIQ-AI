# RivalIQ AI | Global competitive intelligence

An authenticated research workspace for discovering companies, comparing competitors and generating source-linked intelligence. Built as a placement portfolio project, not a certified commercial research service. No fabricated runtime datasets.

## Features
- Global LEI registry discovery; web evidence search with provider fallback.
- Competitor classification, SWOT, business model and evidence coverage scoring.
- SEC XBRL financial extraction, historical FX normalization, pricing and review analysis.
- Nine specialized asynchronous workers with dependency orchestration, persistent jobs, telemetry and partial failure handling.
- Evidence verification, semantic retrieval and multilingual RAG; optional PostgreSQL/pgvector and Redis.
- Private research workspaces, watchlists, monitoring, alerts, strategy hypotheses and PDF/XLSX/CSV exports.

## Quick start (Windows PowerShell)
```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
.venv\Scripts\python.exe -m uvicorn app.main:app --env-file .env
```
Set `ALLOW_SIGNUP=1` in the local `.env` for initial account creation. Open http://127.0.0.1:8000. Add Gemini and Tavily keys privately for live research; Brave is optional. Never commit `.env`. Disable signup after creating your account. Linux/macOS: use `python3`, `cp`, and `.venv/bin/python` instead. Local HTTP only: `COOKIE_SECURE=0`.

## Architecture
```mermaid
flowchart TD
 UI[Native HTML CSS JS workspace] --> API[FastAPI session and tenant controls]
 API --> Q[Persistent SQL queue]
 Q --> O[Async dependency orchestrator]
 O --> A[Company / competitor / finance / news / pricing / sentiment workers]
 A --> V[Verification and strategy workers]
 V --> R[Report worker]
 A --> P[Public registries, search, SEC and Gemini]
 API --> DB[(SQLite or PostgreSQL)]
 O --> DB
 DB --> K[Evidence retrieval / pgvector]
 K --> UI
 O --> C[(Optional Redis cache)]
```
See [deployment guide](docs/DEPLOYMENT.md), [interview notes](docs/INTERVIEW.md), and [development history](docs/DEVELOPMENT_HISTORY.md) (historical descriptions are superseded by this README).

## Tests and verification
```sh
python -m pip install pytest
python -m pytest -q
node --check web/app.js
```
A local browser smoke script and opt-in live provider check are included. Local HTTP health endpoint was checked successfully; Chromium navigation was blocked by the execution environment. Cloud integration, Docker image build, actual provider requests, external security audit and public deployment are not verified. Existing tests use controlled fixtures, not real provider calls. Previous local benchmark is in `benchmarks/results.json` (Level 9 sequential empty SQLite tests, not cloud performance).

## Limitations
One application worker only. Running jobs interrupted by crashes require explicit restart; scheduled monitoring requires an awake server. API request caps are not dollar caps. LEI and SEC datasets do not cover every company. AI evidence and verification use snippets and cannot guarantee truth. No email verification, MFA or password recovery. Native JS frontend, not React. Tenant filtering is application-level, not PostgreSQL RLS. Do not publish sensitive or proprietary data. Review and verify live integrations before CV claims.

## v1.0.1 hotfix
See [HOTFIX.md](HOTFIX.md) for changes and verification limitations. Existing databases and environment files are retained by the separate Windows update package.

## v1.0.2 reliability update
See [RELIABILITY.md](RELIABILITY.md) for bounded Gemini fallback, manual checkpoint recovery and selective retries. Existing credentials and database are retained.

## v1.0.3 verification update

See [VERIFICATION_FIX.md](VERIFICATION_FIX.md) for the structured response parser, claim checkpoints, evidence deduplication, and Windows retest instructions.


# RivalIQ AI

### Multi-Agent AI Competitive Intelligence Platform

An evidence-driven competitive intelligence platform that transforms public market data into actionable business insights using AI agents, live search, semantic retrieval and cloud infrastructure.

[Live Application](https://rivaliq-ai.onrender.com) |
[GitHub Repository](https://github.com/atharvmahajan4/RivalIQ-AI)

![Python](https://img.shields.io/badge/Python-3.13-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-green)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-blue)
![Redis](https://img.shields.io/badge/Redis-Cache-red)
![Docker](https://img.shields.io/badge/Docker-Containerized-blue)
![Tests](https://img.shields.io/badge/Tests-85%20Passed-brightgreen)
![Deployment](https://img.shields.io/badge/Deployment-Live-brightgreen)

## Project Overview

RivalIQ AI is a cloud-deployed research workspace designed to help users discover companies, analyze competitors, explore market opportunities and generate evidence-linked strategic insights.

The platform combines multiple AI agents, real-world information providers, persistent research jobs and retrieval-augmented generation within an authenticated workspace.

## Key Features

- Nine specialized AI agents
- Live company and competitor research
- Evidence-linked SWOT analysis
- Financial and market intelligence
- Competitor relevance scoring
- AI-assisted claim verification
- Retrieval-Augmented Generation (RAG)
- Semantic evidence search
- Multilingual knowledge assistant
- AI-powered Strategy Studio
- Watchlists and competitive alerts
- Persistent research history
- PDF, XLSX and CSV exports
- Multi-user authentication
- Database-backed API usage controls
- Automatic provider retries and model fallback
- Redis-backed search caching

## System Architecture

```mermaid
flowchart TD
    U[User] --> UI[HTML CSS JavaScript]
    UI --> API[FastAPI Backend]
    API --> AUTH[Authentication and Tenant Controls]
    API --> Q[Persistent Job Queue]
    Q --> O[Multi-Agent Orchestrator]

    O --> A[Company Discovery]
    O --> B[Competitor Intelligence]
    O --> C[Financial Analysis]
    O --> D[News Intelligence]
    O --> E[Pricing Analysis]
    O --> F[Sentiment Analysis]

    A --> V[Evidence Verification]
    B --> V
    C --> V
    D --> V
    E --> V
    F --> V

    V --> S[Strategy Agent]
    S --> R[Report Agent]

    O --> P[External Data Providers]
    P --> G[Google Gemini]
    P --> T[Tavily Search]
    P --> SEC[SEC EDGAR]
    P --> L[Global LEI Registry]

    API --> DB[(Neon PostgreSQL)]
    O --> DB
    DB --> PG[pgvector]
    PG --> RAG[RAG Knowledge Assistant]
    RAG --> UI
    O --> REDIS[(Upstash Redis)]
```

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | HTML5, CSS3, JavaScript |
| Backend | Python, FastAPI |
| AI | Google Gemini |
| Live Search | Tavily |
| Financial Data | SEC EDGAR |
| Company Discovery | Global LEI Registry |
| ORM | SQLAlchemy |
| Cloud Database | Neon PostgreSQL |
| Vector Search | pgvector |
| Cache | Upstash Redis |
| Local Database | SQLite |
| Containerization | Docker |
| Cloud Hosting | Render |
| Version Control | Git and GitHub |
| Testing | Pytest |

## Multi-Agent Workflow

| Agent | Responsibility |
|---|---|
| Company Discovery | Identifies companies and business context |
| Competitor Intelligence | Discovers and compares competitors |
| Financial Analysis | Extracts supported financial information |
| News Intelligence | Collects relevant news evidence |
| Pricing Analysis | Examines available pricing information |
| Sentiment Analysis | Analyzes available review evidence |
| Verification | Checks claims against supporting sources |
| Strategy | Generates evidence-linked strategic hypotheses |
| Report | Consolidates research findings |

## Cloud Infrastructure

The application is deployed using:

- Render: Docker-based application hosting
- Neon: Persistent PostgreSQL database
- pgvector: Semantic retrieval
- Upstash: Redis search caching
- GitHub: Source control and automatic deployment

The cloud services are configured in the Singapore region.

## Reliability Engineering

The platform incorporates:

- Bounded exponential-backoff retries
- Gemini model fallback
- Invalid JSON response detection
- Controlled JSON recovery attempts
- Provider error logging
- Daily API request budgets
- Persistent research jobs
- Partial failure handling
- Tenant-specific research isolation
- Redis caching

## Installation

Clone the repository:

```bash
git clone https://github.com/atharvmahajan4/RivalIQ-AI.git
cd RivalIQ-AI
```

Create a virtual environment:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Create the local environment file:

```powershell
Copy-Item .env.example .env
```

Configure your own API credentials in `.env`.

Never commit API keys or database credentials.

For initial local registration, configure:

```env
ALLOW_SIGNUP=1
COOKIE_SECURE=0
```

Start the application:

```bash
python -m uvicorn app.main:app --env-file .env
```

Open:

http://127.0.0.1:8000

## Automated Testing

Install the testing dependencies:

```bash
python -m pip install pytest pytest-asyncio
```

Run the test suite:

```bash
python -m pytest -q --tb=short --import-mode=importlib
```

Latest recorded local test results:

| Metric | Result |
|---|---|
| Tests passed | 85 |
| Tests failed | 0 |
| Warnings | 1 |
| Success rate | 100% |

These results represent the existing automated test suite, not a guarantee of production reliability.

## Stability Update

Recent improvements include:

- Fixed Strategy Studio function naming conflict
- Improved Gemini JSON response handling
- Added bounded invalid-response recovery
- Increased competitive analysis output allowance
- Added provider diagnostic logging
- Improved search cache retention

## Security

- Environment-based credential management
- Password-based authentication
- Secure production cookies
- Application-level tenant isolation
- Authentication rate limits
- Per-user and global provider budgets

## Known Limitations

- Free hosting may experience cold starts.
- External API availability and quotas affect research.
- AI-generated insights require human verification.
- Financial and company registry coverage varies.
- Monitoring requires an active server.
- Email verification, MFA and password recovery are not implemented.
- Production-scale load testing and independent security auditing remain pending.
- Research findings are informational and not professional investment advice.

## Future Roadmap

- Email verification and password recovery
- Multi-user load testing
- Provider-specific quota management
- Improved operational monitoring
- Distributed background workers
- Additional financial data integrations
- Advanced research dashboards

## Documentation

- [Deployment Guide](docs/DEPLOYMENT.md)
- [Interview Notes](docs/INTERVIEW.md)
- [Development History](docs/DEVELOPMENT_HISTORY.md)
- [Reliability Improvements](RELIABILITY.md)
- [Verification Improvements](VERIFICATION_FIX.md)

## Developer

**Atharv Mahajan**

Engineering Student | Cloud Computing | AI Applications

GitHub: https://github.com/atharvmahajan4

## Disclaimer

RivalIQ AI is an educational and engineering portfolio project. It uses publicly available information and AI-assisted analysis. It is not a certified commercial intelligence or financial advisory service.

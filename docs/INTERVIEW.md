# Placement preparation

## CV draft (adjust to personally completed and verified work)
RivalIQ AI — Multi-Agent Competitive Intelligence Platform | Python, FastAPI, SQLAlchemy, PostgreSQL, JavaScript, Docker
- Implemented a nine-worker asynchronous research pipeline with dependency scheduling, persistent jobs, retry handling and execution telemetry.
- Designed evidence-linked competitor analysis, financial normalization, claim checking and RAG retrieval with optional pgvector and Redis integrations.
- Implemented session-based access controls, tenant-scoped data access and API quotas; validated with local automated tests.
- Prepared Docker and CI/CD configuration for cloud deployment; add live URL only after verification.

## Interview practice
1. Why nine agents? Distinct retrieval/analysis responsibilities; independent tasks run concurrently, dependent tasks use previous outputs. Fixed graph, not autonomous planning.
2. Why RAG? Retrieve relevant saved source snippets via embeddings, then ground answers in evidence. Similarity is not factual confidence.
3. Why PostgreSQL? Durable relational storage, transactions and vector extension. SQLite is a local fallback.
4. What happens on API failure? Alternate configured provider, bounded retries, partial outputs and clear limitations; never fabricate missing data.
5. How is data isolated? Session token hash, context-scoped SQLAlchemy statements, explicit vector owner predicate; raw SQL and joins need individual review.
6. How do you control costs? Database-backed per-user/global request caps, bounded output, caching and optional monitoring. Not a monetary guarantee.
7. How do you verify facts? Fresh evidence, source domain checks and quote validation; snippet semantics remain AI-assessed.
8. What is the biggest limitation? Live deployment, full document verification, browser and cloud integration still need validation.
9. How do you measure performance? Reproducible local endpoint benchmarks; separate network, LLM latency and concurrent load tests.
10. How would you scale? Separate durable queue workers with leases, distributed scheduling, database RLS and observability before increasing replicas.

## Demo flow
Sign in → discover a company → research → inspect source links → compare companies → run agents → inspect telemetry → verify claims → ask knowledge library → export report. Use real data only; explain unavailable fields. Be ready to walk through app/agents.py, app/security.py, app/limits.py and app/intelligence.py.

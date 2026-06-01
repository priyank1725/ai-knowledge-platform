# Quick Start

1. cp .env.example .env
2. docker-compose up --build
3. Open http://localhost:8000/docs
4. Run seed:
   docker exec -it ai-knowledge-platform_api_1 \
   env PYTHONPATH=/app python scripts/seed.py
5. Login and test APIs


# AI Knowledge Platform

A FastAPI-based multi-tenant AI knowledge platform for storing documents, organizing them with categories and tags, evaluating tenant-defined rules, generating embeddings with Sentence Transformers, and performing semantic search with PostgreSQL pgvector.

The project is intentionally kept assignment-focused: it uses FastAPI, PostgreSQL, SQLAlchemy sessions, pgvector, and a simple synchronous worker process without Redis, Celery, or external queue infrastructure.

## Project Overview

The platform supports:

- Multi-tenant resource isolation using JWT bearer tokens
- CRUD APIs for tenants, documents, categories, tags, and rules
- Rule evaluation against documents
- Rule execution tracking
- Document embedding generation using `sentence-transformers`
- Semantic search using pgvector similarity operators
- Asynchronous document processing through a database-backed `jobs` table
- Job status polling

All successful API responses follow a consistent envelope:

```json
{
  "success": true,
  "data": {},
  "meta": {}
}
```

Errors are returned with the same top-level shape:

```json
{
  "success": false,
  "data": null,
  "meta": {
    "error": {
      "detail": "Error message",
      "status_code": 400
    }
  }
}
```

## Architecture

```text
Client
  |
  | HTTP + Authorization: Bearer <token>
  v
FastAPI Routers
  |
  | SQLAlchemy Session
  v
PostgreSQL + pgvector
  |
  | pending jobs
  v
Document Worker
  |
  | EmbeddingService + RuleEvaluator
  v
documents.embedding + rule_executions + jobs.status
```

Project layout:

```text
app/
  api/
    category.py
    dependencies.py
    document.py
    job.py
    responses.py
    rule.py
    search.py
    tag.py
    tenant.py
  db/
    database.py
    base.py
  schemas/
    category.py
    document.py
    job.py
    rule.py
    tag.py
    tenant.py
  services/
    document_processor.py
    embedding_service.py
    rule_evaluator.py
  workers/
    document_worker.py
  main.py
  table.sql
```

## Multi-Tenant Design

Tenant isolation is enforced through JWT authentication.

Login requests include a `tenant_id`. The generated JWT stores that `tenant_id`, and tenant-scoped API dependencies derive the active tenant from the bearer token rather than trusting a client-supplied tenant header.

Example:

```bash
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin","tenant_id":1}' \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['data']['access_token'])")

curl http://127.0.0.1:8000/documents \
  -H "Authorization: Bearer $TOKEN"
```

Design details:

- `app/api/dependencies.py` defines `get_tenant_id()`.
- `get_tenant_id()` validates the JWT and extracts `tenant_id`.
- Missing or invalid bearer tokens return `401`.
- Tenant-owned resources are always queried with `tenant_id`.
- Cross-tenant resource access returns `404`.
- Documents, categories, tags, rules, jobs, and search are tenant-scoped.

Tenants themselves and the login endpoint are global administrative resources and do not require a bearer token.

## Database Schema Overview

Main tables:

- `tenants`
  - Stores tenant records.

- `categories`
  - Tenant-scoped document categories.

- `tags`
  - Tenant-scoped tags.

- `documents`
  - Stores tenant-owned documents.
  - Includes `status` for async processing state.
  - Includes `embedding vector(384)` for semantic search.

- `document_tags`
  - Many-to-many mapping between documents and tags.

- `rules`
  - Tenant-scoped rule definitions.
  - `conditions` is stored as `JSONB`.
  - `enabled` controls whether a rule participates in processing.

- `rule_executions`
  - Stores evaluation results for each rule/document pair.

- `jobs`
  - Database-backed async processing queue.
  - Tracks `status`, `retry_count`, timestamps, and document association.

pgvector is enabled with:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

## Rule Engine Design

Rules are stored in this format:

```json
{
  "field": "title",
  "operator": "contains",
  "value": "invoice"
}
```

Supported operators:

- `equals`
- `contains`
- `greater_than`
- `less_than`
- `in`

Rule validation is implemented with Pydantic in `app/schemas/rule.py`.

Rule execution is handled by `RuleEvaluator`:

```text
document + enabled tenant rules
  -> RuleEvaluator.evaluate()
  -> rule_executions rows
```

Rule executions are deleted and reinserted during processing to prevent duplicate execution rows if a failed job is retried.

## Semantic Search Design

Embeddings are generated with:

```text
sentence-transformers/all-MiniLM-L6-v2
```

The model produces 384-dimensional vectors, matching:

```sql
embedding vector(384)
```

`EmbeddingService` is responsible for:

- Lazy-loading the Sentence Transformer model
- Generating document/query embeddings
- Converting vectors to pgvector-compatible string format

Semantic search endpoint:

```text
GET /search?q=<query>
```

Search uses pgvector cosine distance:

```sql
embedding <=> CAST(:query_vector AS vector)
```

The API returns:

- document id
- title
- similarity score

Results are tenant-scoped and sorted by best similarity.

## Async Processing Workflow

`POST /documents` returns immediately and does not generate embeddings inline.

Request flow:

```text
POST /documents
  -> insert document with status = pending
  -> insert job with status = pending
  -> return document + job
```

Worker flow:

```text
Pick pending/failed job
  -> mark job/document as processing
  -> generate embedding
  -> store documents.embedding
  -> evaluate enabled tenant rules
  -> insert rule_executions
  -> mark job/document as completed
```

Failure flow:

```text
processing error
  -> rollback processing transaction
  -> mark job/document as failed
  -> increment retry_count
```

Retry and idempotency:

- Failed jobs are retried while `retry_count < 3`.
- Completed jobs are not picked again.
- Job claiming uses `FOR UPDATE SKIP LOCKED` to prevent duplicate processing by concurrent workers.
- Rule executions are cleared before reinsertion to avoid duplicates on retry.

## API Endpoints

### Authentication

```text
POST /auth/login
```

### Tenants

```text
POST /tenants
GET  /tenants
```

### Documents

```text
POST   /documents
GET    /documents
GET    /documents/{document_id}
DELETE /documents/{document_id}
```

Document listing supports:

```text
page        integer, default 1
limit       integer, default 20, max 100
status      pending | processing | completed | failed
category_id integer
sort_order  asc | desc
```

Example:

```text
GET /documents?page=1&limit=20&status=completed&category_id=1&sort_order=desc
```

### Categories

```text
POST   /categories
GET    /categories
GET    /categories/{category_id}
PUT    /categories/{category_id}
DELETE /categories/{category_id}
```

### Tags

```text
POST   /tags
GET    /tags
GET    /tags/{tag_id}
PUT    /tags/{tag_id}
DELETE /tags/{tag_id}
```

### Rules

```text
POST   /rules
GET    /rules
GET    /rules/{rule_id}
PUT    /rules/{rule_id}
DELETE /rules/{rule_id}
```

### Jobs

```text
GET /jobs/{job_id}
```

### Search

```text
GET /search?q=<query>
```

## Environment Variables

The app loads configuration from `.env` using `python-dotenv`.

```text
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/ai_platform
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_DB=ai_platform
REDIS_URL=redis://localhost:6379/0
JWT_SECRET=replace-with-a-long-random-secret
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=60
AUTH_USERNAME=admin
AUTH_PASSWORD=change-me
EMBEDDING_MODEL=all-MiniLM-L6-v2
```

Do not commit production secrets. `.env.example` documents required variables, while `.env` is for local development.

## Setup Instructions

1. Create and activate a virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Create a local environment file:

```bash
cp .env.example .env
```

4. Configure environment variables in `.env`:

```text
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/ai_platform
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_DB=ai_platform
REDIS_URL=redis://localhost:6379/0
JWT_SECRET=replace-with-a-long-random-secret
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=60
AUTH_USERNAME=admin
AUTH_PASSWORD=change-me
EMBEDDING_MODEL=all-MiniLM-L6-v2
```

5. Ensure PostgreSQL is running.

6. Create the database:

```bash
createdb ai_platform
```

7. Apply the schema:

```bash
psql -d ai_platform -f app/table.sql
```

8. Seed sample data:

```bash
venv/bin/python scripts/seed.py
```

The application reads configuration from environment variables through `python-dotenv`.

## How to Run

### Local

Start the API server:

```bash
source venv/bin/activate
uvicorn app.main:app --reload
```

Open API docs:

```text
http://127.0.0.1:8000/docs
```

Run one pending document job:

```bash
venv/bin/python -m app.workers.document_worker
```

Run the worker continuously from Python:

```python
from app.workers.document_worker import run_forever

run_forever()
```

### Docker

Start PostgreSQL with pgvector, Redis, and the API:

```bash
docker compose up --build
```

The compose file starts:

- `db`: PostgreSQL with pgvector
- `redis`: Redis on port `6379`
- `api`: FastAPI service on port `8000`

PostgreSQL data is persisted in the `postgres_data` Docker volume. Redis uses a separate `redis_data` volume.

Verify the API is running:

```text
http://localhost:8000/docs
```

Verify PostgreSQL starts automatically:

```bash
docker compose ps db
```

Verify Redis starts automatically:

```bash
docker compose ps redis
```

Seed the Docker database:

```bash
docker compose exec api python scripts/seed.py
```

Run one pending document job in Docker:

```bash
docker compose exec api python -m app.workers.document_worker
```

## Example Requests

Create tenants:

```bash
curl -X POST http://127.0.0.1:8000/tenants \
  -H "Content-Type: application/json" \
  -d '{"name":"Tenant One"}'

curl -X POST http://127.0.0.1:8000/tenants \
  -H "Content-Type: application/json" \
  -d '{"name":"Tenant Two"}'
```

Login for Tenant 1:

```bash
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin","tenant_id":1}' \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['data']['access_token'])")
```

Create a category:

```bash
curl -X POST http://127.0.0.1:8000/categories \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"name":"Finance"}'
```

Create a rule:

```bash
curl -X POST http://127.0.0.1:8000/rules \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "name": "Invoice title rule",
    "conditions": {
      "field": "title",
      "operator": "contains",
      "value": "invoice"
    },
    "enabled": true
  }'
```

Create a document:

```bash
curl -X POST http://127.0.0.1:8000/documents \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{
    "title": "April Invoice",
    "content": "Invoice for April services",
    "category_id": 1
  }'
```

Run the worker:

```bash
venv/bin/python -m app.workers.document_worker
```

Check job status:

```bash
curl http://127.0.0.1:8000/jobs/1 \
  -H "Authorization: Bearer $TOKEN"
```

List documents with filters:

```bash
curl "http://127.0.0.1:8000/documents?page=1&limit=10&status=completed&sort_order=desc" \
  -H "Authorization: Bearer $TOKEN"
```

Run semantic search:

```bash
curl "http://127.0.0.1:8000/search?q=invoice" \
  -H "Authorization: Bearer $TOKEN"
```

Verify tenant isolation:

```bash
curl http://127.0.0.1:8000/documents \
  -H "Authorization: Bearer $TOKEN"

TENANT_TWO_TOKEN=$(curl -s -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin","tenant_id":2}' \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['data']['access_token'])")

curl http://127.0.0.1:8000/documents \
  -H "Authorization: Bearer $TENANT_TWO_TOKEN"
```

Tenant 1 and Tenant 2 will only see their own documents.

## Tradeoffs and Design Decisions

- Raw SQL with SQLAlchemy sessions was used because the assignment schema already exists and includes pgvector-specific types.
- JWT authentication stores `tenant_id` in the token so tenant isolation is derived from authenticated identity instead of a trusted header.
- A simple environment-backed username/password login is used because there is no users table in the assignment schema.
- The worker uses the database as a queue to avoid Redis/Celery complexity.
- `FOR UPDATE SKIP LOCKED` prevents duplicate processing across concurrent workers.
- Rule execution rows are deleted and reinserted during processing retries to keep processing idempotent.
- Embedding generation is synchronous inside the worker. This keeps the implementation simple while moving expensive work out of the request/response path.
- The first embedding generation may download/cache the Sentence Transformer model, depending on the local environment.
- Search uses cosine distance with pgvector and returns `1 - distance` as a similarity score.
- Docker support is included for local evaluation, but production deployment would need stronger secret management and image hardening.
- The implementation does not include migrations or production observability because the focus is backend feature completeness.
- Jobs stuck in `processing` after a worker crash are not automatically recovered. A production system would add a timeout or heartbeat-based requeue mechanism.
- There is no database-level unique constraint on `jobs.document_id`; the current API creates one job per document, but production requeue flows should enforce this constraint.

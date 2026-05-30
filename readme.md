# AI Knowledge Platform

A FastAPI-based multi-tenant AI knowledge platform for storing documents, organizing them with categories and tags, evaluating tenant-defined rules, generating embeddings with Sentence Transformers, and performing semantic search with PostgreSQL pgvector.

The project is intentionally kept assignment-focused: it uses FastAPI, PostgreSQL, SQLAlchemy sessions, pgvector, and a simple synchronous worker process without Redis, Celery, or external queue infrastructure.

## Project Overview

The platform supports:

- Multi-tenant resource isolation using the `X-Tenant-Id` request header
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
  | HTTP + X-Tenant-Id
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

Tenant isolation is enforced using the `X-Tenant-Id` HTTP header.

Example:

```bash
curl http://127.0.0.1:8000/documents \
  -H "X-Tenant-Id: 1"
```

Design details:

- `app/api/dependencies.py` defines `get_tenant_id()`.
- Missing `X-Tenant-Id` returns `400`.
- Non-positive tenant IDs return `400`.
- Tenant-owned resources are always queried with `tenant_id`.
- Cross-tenant resource access returns `404`.
- Documents, categories, tags, rules, jobs, and search are tenant-scoped.

Tenants themselves are global administrative resources and do not require `X-Tenant-Id`.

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

## Setup Instructions

1. Create and activate a virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r req.txt
```

3. Ensure PostgreSQL is running.

4. Create the database:

```bash
createdb ai_platform
```

5. Apply the schema:

```bash
psql -d ai_platform -f app/table.sql
```

6. Confirm the database URL in `app/db/database.py`:

```python
DATABASE_URL = "postgresql://postgres:postgres@localhost:5432/ai_platform"
```

Update the username/password if your local PostgreSQL credentials differ.

## How to Run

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

Create a category:

```bash
curl -X POST http://127.0.0.1:8000/categories \
  -H "Content-Type: application/json" \
  -H "X-Tenant-Id: 1" \
  -d '{"name":"Finance"}'
```

Create a rule:

```bash
curl -X POST http://127.0.0.1:8000/rules \
  -H "Content-Type: application/json" \
  -H "X-Tenant-Id: 1" \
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
  -H "X-Tenant-Id: 1" \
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
  -H "X-Tenant-Id: 1"
```

List documents with filters:

```bash
curl "http://127.0.0.1:8000/documents?page=1&limit=10&status=completed&sort_order=desc" \
  -H "X-Tenant-Id: 1"
```

Run semantic search:

```bash
curl "http://127.0.0.1:8000/search?q=invoice" \
  -H "X-Tenant-Id: 1"
```

Verify tenant isolation:

```bash
curl http://127.0.0.1:8000/documents \
  -H "X-Tenant-Id: 1"

curl http://127.0.0.1:8000/documents \
  -H "X-Tenant-Id: 2"
```

Tenant 1 and Tenant 2 will only see their own documents.

## Tradeoffs and Design Decisions

- Raw SQL with SQLAlchemy sessions was used because the assignment schema already exists and includes pgvector-specific types.
- `X-Tenant-Id` is simple and explicit for assignment evaluation. In production, tenant identity would usually come from authenticated user claims.
- The worker uses the database as a queue to avoid Redis/Celery complexity.
- `FOR UPDATE SKIP LOCKED` prevents duplicate processing across concurrent workers.
- Rule execution rows are deleted and reinserted during processing retries to keep processing idempotent.
- Embedding generation is synchronous inside the worker. This keeps the implementation simple while moving expensive work out of the request/response path.
- The first embedding generation may download/cache the Sentence Transformer model, depending on the local environment.
- Search uses cosine distance with pgvector and returns `1 - distance` as a similarity score.
- The implementation does not include authentication, authorization, migrations, Docker, or production observability because the focus is backend feature completeness.
- Jobs stuck in `processing` after a worker crash are not automatically recovered. A production system would add a timeout or heartbeat-based requeue mechanism.
- There is no database-level unique constraint on `jobs.document_id`; the current API creates one job per document, but production requeue flows should enforce this constraint.

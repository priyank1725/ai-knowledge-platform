from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.dependencies import get_tenant_id
from app.api.responses import success_response
from app.db.database import get_db
from app.services.embedding_service import EmbeddingService

router = APIRouter()


@router.get("/search")
def search_documents(
    q: str = Query(..., min_length=1),
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    embedding_service = EmbeddingService()
    query_embedding = embedding_service.generate_embedding(q)
    query_vector = embedding_service.to_pgvector(query_embedding)

    result = db.execute(
        text("""
        SELECT
            id,
            title,
            1 - (embedding <=> CAST(:query_vector AS vector)) AS similarity
        FROM documents
        WHERE tenant_id = :tenant_id
          AND embedding IS NOT NULL
        ORDER BY embedding <=> CAST(:query_vector AS vector)
        """),
        {"tenant_id": tenant_id, "query_vector": query_vector},
    )

    documents = [
        {
            "id": row.id,
            "title": row.title,
            "similarity": float(row.similarity),
        }
        for row in result.fetchall()
    ]

    return success_response(documents, {"query": q, "count": len(documents)})

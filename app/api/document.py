from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.dependencies import get_tenant_id
from app.api.responses import success_response
from app.db.database import get_db
from app.schemas.document import DocumentCreate

router = APIRouter()


def row_to_dict(row):
    return dict(row._mapping)


def tenant_exists(db: Session, tenant_id: int) -> bool:
    result = db.execute(
        text("SELECT id FROM tenants WHERE id = :tenant_id"),
        {"tenant_id": tenant_id},
    )
    return result.fetchone() is not None


def category_belongs_to_tenant(db: Session, category_id: int, tenant_id: int) -> bool:
    result = db.execute(
        text("""
        SELECT id
        FROM categories
        WHERE id = :category_id AND tenant_id = :tenant_id
        """),
        {"category_id": category_id, "tenant_id": tenant_id},
    )
    return result.fetchone() is not None


@router.post("/documents")
def create_document(
    payload: DocumentCreate,
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    if not tenant_exists(db, tenant_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tenant does not exist",
        )

    if payload.category_id is not None and not category_belongs_to_tenant(
        db,
        payload.category_id,
        tenant_id,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Category does not exist for this tenant",
        )

    result = db.execute(
        text("""
        INSERT INTO documents(tenant_id, title, content, category_id, status)
        VALUES(:tenant_id, :title, :content, :category_id, 'pending')
        RETURNING id, tenant_id, title, content, category_id, status, created_at
        """),
        {
            "tenant_id": tenant_id,
            "title": payload.title,
            "content": payload.content,
            "category_id": payload.category_id,
        },
    )
    row = result.fetchone()
    document = row_to_dict(row)

    job_result = db.execute(
        text("""
        INSERT INTO jobs(document_id, status, retry_count)
        VALUES(:document_id, 'pending', 0)
        RETURNING id, document_id, status, retry_count, created_at, updated_at
        """),
        {"document_id": document["id"]},
    )
    job = row_to_dict(job_result.fetchone())

    db.commit()

    return success_response(
        {
            "document": document,
            "job": job,
        },
        {"message": "Document queued for processing"},
    )


@router.get("/documents")
def list_documents(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    status_filter: Literal["pending", "processing", "completed", "failed"] | None = Query(
        default=None,
        alias="status",
    ),
    category_id: int | None = Query(default=None, gt=0),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    where_clauses = ["tenant_id = :tenant_id"]
    params = {"tenant_id": tenant_id}

    if status_filter is not None:
        where_clauses.append("status = :status")
        params["status"] = status_filter

    if category_id is not None:
        where_clauses.append("category_id = :category_id")
        params["category_id"] = category_id

    where_sql = " AND ".join(where_clauses)
    order_sql = "ASC" if sort_order == "asc" else "DESC"

    count_result = db.execute(
        text(f"""
        SELECT COUNT(*) AS total
        FROM documents
        WHERE {where_sql}
        """),
        params,
    )
    total = count_result.scalar() or 0

    result = db.execute(
        text(f"""
        SELECT id, tenant_id, title, content, category_id, status, created_at
        FROM documents
        WHERE {where_sql}
        ORDER BY created_at {order_sql}, id {order_sql}
        LIMIT :limit OFFSET :offset
        """),
        {
            **params,
            "limit": limit,
            "offset": (page - 1) * limit,
        },
    )

    documents = [row_to_dict(row) for row in result.fetchall()]

    return success_response(
        documents,
        {
            "page": page,
            "limit": limit,
            "total": total,
            "filters": {
                "status": status_filter,
                "category_id": category_id,
            },
            "sort": {
                "field": "created_at",
                "order": sort_order,
            },
        },
    )


@router.get("/documents/{document_id}")
def get_document(
    document_id: int = Path(..., gt=0),
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
        SELECT id, tenant_id, title, content, category_id, status, created_at
        FROM documents
        WHERE id = :document_id AND tenant_id = :tenant_id
        """),
        {"document_id": document_id, "tenant_id": tenant_id},
    )
    row = result.fetchone()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    return success_response(row_to_dict(row))


@router.delete("/documents/{document_id}")
def delete_document(
    document_id: int = Path(..., gt=0),
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    db.execute(
        text("""
        DELETE FROM rule_executions
        WHERE document_id IN (
            SELECT id
            FROM documents
            WHERE id = :document_id AND tenant_id = :tenant_id
        )
        """),
        {"document_id": document_id, "tenant_id": tenant_id},
    )
    db.execute(
        text("""
        DELETE FROM jobs
        WHERE document_id IN (
            SELECT id
            FROM documents
            WHERE id = :document_id AND tenant_id = :tenant_id
        )
        """),
        {"document_id": document_id, "tenant_id": tenant_id},
    )

    result = db.execute(
        text("""
        DELETE FROM documents
        WHERE id = :document_id AND tenant_id = :tenant_id
        RETURNING id
        """),
        {"document_id": document_id, "tenant_id": tenant_id},
    )
    row = result.fetchone()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    db.commit()

    return success_response({"id": row.id, "deleted": True})

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.dependencies import get_tenant_id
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
        INSERT INTO documents(tenant_id, title, content, category_id)
        VALUES(:tenant_id, :title, :content, :category_id)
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
    db.commit()

    return {
        "success": True,
        "data": row_to_dict(row),
    }


@router.get("/documents")
def list_documents(
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
        SELECT id, tenant_id, title, content, category_id, status, created_at
        FROM documents
        WHERE tenant_id = :tenant_id
        ORDER BY id
        """),
        {"tenant_id": tenant_id},
    )

    documents = [row_to_dict(row) for row in result.fetchall()]

    return {
        "success": True,
        "data": documents,
    }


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

    return {
        "success": True,
        "data": row_to_dict(row),
    }


@router.delete("/documents/{document_id}")
def delete_document(
    document_id: int = Path(..., gt=0),
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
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

    return {
        "success": True,
        "data": {
            "id": row.id,
            "deleted": True,
        },
    }

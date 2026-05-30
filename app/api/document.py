from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.dependencies import get_tenant_id
from app.db.database import get_db
from app.schemas.document import DocumentCreate
from app.services.embedding_service import EmbeddingService
from app.services.rule_evaluator import RuleEvaluator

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


def get_enabled_rules(db: Session, tenant_id: int):
    result = db.execute(
        text("""
        SELECT id, conditions
        FROM rules
        WHERE tenant_id = :tenant_id AND enabled = TRUE
        ORDER BY id
        """),
        {"tenant_id": tenant_id},
    )
    return result.fetchall()


def store_rule_executions(db: Session, document_id: int, rule_results: list[dict]):
    if not rule_results:
        return

    db.execute(
        text("""
        INSERT INTO rule_executions(rule_id, document_id, matched)
        VALUES(:rule_id, :document_id, :matched)
        """),
        [
            {
                "rule_id": result["rule_id"],
                "document_id": document_id,
                "matched": result["matched"],
            }
            for result in rule_results
        ],
    )


def store_document_embedding(
    db: Session,
    document_id: int,
    tenant_id: int,
    embedding: str,
):
    db.execute(
        text("""
        UPDATE documents
        SET embedding = CAST(:embedding AS vector)
        WHERE id = :document_id AND tenant_id = :tenant_id
        """),
        {
            "document_id": document_id,
            "tenant_id": tenant_id,
            "embedding": embedding,
        },
    )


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
    document = row_to_dict(row)

    embedding_service = EmbeddingService()
    embedding = embedding_service.generate_embedding(payload.content)
    store_document_embedding(
        db,
        document["id"],
        tenant_id,
        embedding_service.to_pgvector(embedding),
    )

    evaluator = RuleEvaluator()
    rule_results = []

    for rule in get_enabled_rules(db, tenant_id):
        conditions = rule.conditions if isinstance(rule.conditions, dict) else {}
        matched = evaluator.evaluate(conditions, document)
        rule_results.append({"rule_id": rule.id, "matched": matched})

    store_rule_executions(db, document["id"], rule_results)
    db.commit()

    return {
        "success": True,
        "data": document,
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

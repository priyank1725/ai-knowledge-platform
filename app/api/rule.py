from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.dependencies import get_tenant_id
from app.api.responses import success_response
from app.db.database import get_db
from app.schemas.rule import RuleCreate, RuleUpdate

router = APIRouter()


def row_to_dict(row):
    return dict(row._mapping)


@router.post("/rules")
def create_rule(
    payload: RuleCreate,
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
        INSERT INTO rules(tenant_id, name, conditions, enabled)
        VALUES(:tenant_id, :name, CAST(:conditions AS JSONB), :enabled)
        RETURNING id, tenant_id, name, conditions, enabled, created_at
        """),
        {
            "tenant_id": tenant_id,
            "name": payload.name,
            "conditions": payload.conditions.model_dump_json(),
            "enabled": payload.enabled,
        },
    )
    row = result.fetchone()
    db.commit()

    return success_response(row_to_dict(row))


@router.get("/rules")
def list_rules(
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
        SELECT id, tenant_id, name, conditions, enabled, created_at
        FROM rules
        WHERE tenant_id = :tenant_id
        ORDER BY id
        """),
        {"tenant_id": tenant_id},
    )

    rules = [row_to_dict(row) for row in result.fetchall()]

    return success_response(rules, {"count": len(rules)})


@router.get("/rules/{rule_id}")
def get_rule(
    rule_id: int = Path(..., gt=0),
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
        SELECT id, tenant_id, name, conditions, enabled, created_at
        FROM rules
        WHERE id = :rule_id AND tenant_id = :tenant_id
        """),
        {"rule_id": rule_id, "tenant_id": tenant_id},
    )
    row = result.fetchone()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rule not found",
        )

    return success_response(row_to_dict(row))


@router.put("/rules/{rule_id}")
def update_rule(
    payload: RuleUpdate,
    rule_id: int = Path(..., gt=0),
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
        UPDATE rules
        SET name = :name,
            conditions = CAST(:conditions AS JSONB),
            enabled = :enabled
        WHERE id = :rule_id AND tenant_id = :tenant_id
        RETURNING id, tenant_id, name, conditions, enabled, created_at
        """),
        {
            "rule_id": rule_id,
            "tenant_id": tenant_id,
            "name": payload.name,
            "conditions": payload.conditions.model_dump_json(),
            "enabled": payload.enabled,
        },
    )
    row = result.fetchone()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rule not found",
        )

    db.commit()

    return success_response(row_to_dict(row))


@router.delete("/rules/{rule_id}")
def delete_rule(
    rule_id: int = Path(..., gt=0),
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    db.execute(
        text("""
        DELETE FROM rule_executions
        WHERE rule_id IN (
            SELECT id
            FROM rules
            WHERE id = :rule_id AND tenant_id = :tenant_id
        )
        """),
        {"rule_id": rule_id, "tenant_id": tenant_id},
    )

    result = db.execute(
        text("""
        DELETE FROM rules
        WHERE id = :rule_id AND tenant_id = :tenant_id
        RETURNING id
        """),
        {"rule_id": rule_id, "tenant_id": tenant_id},
    )
    row = result.fetchone()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rule not found",
        )

    db.commit()

    return success_response({"id": row.id, "deleted": True})

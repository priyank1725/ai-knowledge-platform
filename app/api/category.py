from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.dependencies import get_tenant_id
from app.db.database import get_db
from app.schemas.category import CategoryCreate, CategoryUpdate

router = APIRouter()


def row_to_dict(row):
    return dict(row._mapping)


@router.post("/categories")
def create_category(
    payload: CategoryCreate,
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
        INSERT INTO categories(tenant_id, name)
        VALUES(:tenant_id, :name)
        RETURNING id, tenant_id, name, created_at
        """),
        {"tenant_id": tenant_id, "name": payload.name},
    )
    row = result.fetchone()
    db.commit()

    return {
        "success": True,
        "data": row_to_dict(row),
    }


@router.get("/categories")
def list_categories(
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
        SELECT id, tenant_id, name, created_at
        FROM categories
        WHERE tenant_id = :tenant_id
        ORDER BY id
        """),
        {"tenant_id": tenant_id},
    )

    categories = [row_to_dict(row) for row in result.fetchall()]

    return {
        "success": True,
        "data": categories,
    }


@router.get("/categories/{category_id}")
def get_category(
    category_id: int = Path(..., gt=0),
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
        SELECT id, tenant_id, name, created_at
        FROM categories
        WHERE id = :category_id AND tenant_id = :tenant_id
        """),
        {"category_id": category_id, "tenant_id": tenant_id},
    )
    row = result.fetchone()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found",
        )

    return {
        "success": True,
        "data": row_to_dict(row),
    }


@router.put("/categories/{category_id}")
def update_category(
    payload: CategoryUpdate,
    category_id: int = Path(..., gt=0),
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
        UPDATE categories
        SET name = :name
        WHERE id = :category_id AND tenant_id = :tenant_id
        RETURNING id, tenant_id, name, created_at
        """),
        {"category_id": category_id, "tenant_id": tenant_id, "name": payload.name},
    )
    row = result.fetchone()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found",
        )

    db.commit()

    return {
        "success": True,
        "data": row_to_dict(row),
    }


@router.delete("/categories/{category_id}")
def delete_category(
    category_id: int = Path(..., gt=0),
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
        DELETE FROM categories
        WHERE id = :category_id AND tenant_id = :tenant_id
        RETURNING id
        """),
        {"category_id": category_id, "tenant_id": tenant_id},
    )
    row = result.fetchone()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found",
        )

    db.commit()

    return {
        "success": True,
        "data": {
            "id": row.id,
            "deleted": True,
        },
    }

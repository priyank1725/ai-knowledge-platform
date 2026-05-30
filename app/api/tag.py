from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.dependencies import get_tenant_id
from app.db.database import get_db
from app.schemas.tag import TagCreate, TagUpdate

router = APIRouter()


def row_to_dict(row):
    return dict(row._mapping)


@router.post("/tags")
def create_tag(
    payload: TagCreate,
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
        INSERT INTO tags(tenant_id, name)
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


@router.get("/tags")
def list_tags(
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
        SELECT id, tenant_id, name, created_at
        FROM tags
        WHERE tenant_id = :tenant_id
        ORDER BY id
        """),
        {"tenant_id": tenant_id},
    )

    tags = [row_to_dict(row) for row in result.fetchall()]

    return {
        "success": True,
        "data": tags,
    }


@router.get("/tags/{tag_id}")
def get_tag(
    tag_id: int = Path(..., gt=0),
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
        SELECT id, tenant_id, name, created_at
        FROM tags
        WHERE id = :tag_id AND tenant_id = :tenant_id
        """),
        {"tag_id": tag_id, "tenant_id": tenant_id},
    )
    row = result.fetchone()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tag not found",
        )

    return {
        "success": True,
        "data": row_to_dict(row),
    }


@router.put("/tags/{tag_id}")
def update_tag(
    payload: TagUpdate,
    tag_id: int = Path(..., gt=0),
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
        UPDATE tags
        SET name = :name
        WHERE id = :tag_id AND tenant_id = :tenant_id
        RETURNING id, tenant_id, name, created_at
        """),
        {"tag_id": tag_id, "tenant_id": tenant_id, "name": payload.name},
    )
    row = result.fetchone()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tag not found",
        )

    db.commit()

    return {
        "success": True,
        "data": row_to_dict(row),
    }


@router.delete("/tags/{tag_id}")
def delete_tag(
    tag_id: int = Path(..., gt=0),
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
        DELETE FROM tags
        WHERE id = :tag_id AND tenant_id = :tenant_id
        RETURNING id
        """),
        {"tag_id": tag_id, "tenant_id": tenant_id},
    )
    row = result.fetchone()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tag not found",
        )

    db.commit()

    return {
        "success": True,
        "data": {
            "id": row.id,
            "deleted": True,
        },
    }

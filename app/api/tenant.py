from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.tenant import TenantCreate

router = APIRouter()

@router.post("/tenants")
def create_tenant(payload: TenantCreate, db: Session = Depends(get_db)):
    result = db.execute(
        text("""
        INSERT INTO tenants(name)
        VALUES(:name)
        RETURNING id, name, created_at
        """),
        {"name": payload.name}
    )
    row = result.fetchone()
    db.commit()

    return {
        "success": True,
        "data": dict(row._mapping)
    }


@router.get("/tenants")
def list_tenants(db: Session = Depends(get_db)):
    result = db.execute(
        text("""
        SELECT id, name, created_at
        FROM tenants
        ORDER BY id
        """)
    )

    tenants = [dict(row._mapping) for row in result.fetchall()]

    return {
        "success": True,
        "data": tenants
    }

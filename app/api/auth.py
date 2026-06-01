from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.responses import success_response
from app.core.config import settings
from app.core.security import create_access_token
from app.db.database import get_db
from app.schemas.auth import LoginRequest

router = APIRouter()


def tenant_exists(db: Session, tenant_id: int) -> bool:
    result = db.execute(
        text("SELECT id FROM tenants WHERE id = :tenant_id"),
        {"tenant_id": tenant_id},
    )
    return result.fetchone() is not None


@router.post("/auth/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    if payload.username != settings.auth_username or payload.password != settings.auth_password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    if not tenant_exists(db, payload.tenant_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tenant does not exist",
        )

    token = create_access_token(
        {
            "sub": payload.username,
            "tenant_id": payload.tenant_id,
        }
    )

    return success_response(
        {
            "access_token": token,
            "token_type": "bearer",
        }
    )

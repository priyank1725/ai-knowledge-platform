from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.dependencies import get_tenant_id
from app.api.responses import success_response
from app.db.database import get_db

router = APIRouter()


@router.get("/jobs/{job_id}")
def get_job(
    job_id: int = Path(..., gt=0),
    tenant_id: int = Depends(get_tenant_id),
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
        SELECT jobs.id,
               jobs.document_id,
               jobs.status,
               jobs.retry_count,
               jobs.created_at,
               jobs.updated_at
        FROM jobs
        JOIN documents ON documents.id = jobs.document_id
        WHERE jobs.id = :job_id
          AND documents.tenant_id = :tenant_id
        """),
        {"job_id": job_id, "tenant_id": tenant_id},
    )
    row = result.fetchone()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    return success_response(dict(row._mapping))

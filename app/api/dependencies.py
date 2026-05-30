from fastapi import Header, HTTPException, status


def get_tenant_id(x_tenant_id: int | None = Header(default=None, alias="X-Tenant-Id")) -> int:
    if x_tenant_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-Tenant-Id header is required",
        )

    if x_tenant_id <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-Tenant-Id must be a positive integer",
        )

    return x_tenant_id

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)
    tenant_id: int = Field(..., gt=0)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

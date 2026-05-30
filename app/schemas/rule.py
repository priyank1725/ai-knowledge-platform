from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class RuleCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(..., min_length=1, max_length=255)
    conditions: dict[str, Any] = Field(..., min_length=1)
    enabled: bool = True


class RuleUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(..., min_length=1, max_length=255)
    conditions: dict[str, Any] = Field(..., min_length=1)
    enabled: bool = True


class RuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    name: str
    conditions: dict[str, Any]
    enabled: bool
    created_at: datetime

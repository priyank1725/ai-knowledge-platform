from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class RuleCondition(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    field: str = Field(..., min_length=1)
    operator: Literal["equals", "contains", "greater_than", "less_than", "in"]
    value: Any


class RuleCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(..., min_length=1, max_length=255)
    conditions: RuleCondition
    enabled: bool = True


class RuleUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(..., min_length=1, max_length=255)
    conditions: RuleCondition
    enabled: bool = True


class RuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    name: str
    conditions: dict[str, Any]
    enabled: bool
    created_at: datetime

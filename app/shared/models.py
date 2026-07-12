from typing import Any

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    execute: bool = True


class QueryRequest(BaseModel):
    sql: str = Field(min_length=3, max_length=5000)


class HealthResponse(BaseModel):
    ok: bool
    mode: str
    environment: str
    agentcore_enabled: bool
    model_provider: str
    bedrock_model_id: str | None = None


class AskResponse(BaseModel):
    sql: str
    reasoning: str
    confidence: str
    source: str
    result: dict[str, Any] | None = None

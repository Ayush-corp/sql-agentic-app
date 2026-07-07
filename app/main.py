from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.agent import draft_sql, is_safe_read_query
from app.config import settings
from app.database import execute_read_query, get_schema_snapshot

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="SQL Analyst Agent", version="0.1.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    execute: bool = True


class QueryRequest(BaseModel):
    sql: str = Field(min_length=3, max_length=5000)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health() -> dict:
    return {
        "ok": True,
        "environment": settings.app_env,
        "llm_enabled": bool(settings.openai_api_key),
    }


@app.get("/api/schema")
def schema() -> dict:
    return {"tables": get_schema_snapshot()}


@app.post("/api/ask")
def ask(request: AskRequest) -> dict:
    try:
        schema_snapshot = get_schema_snapshot()
        drafted = draft_sql(request.question, schema_snapshot)
        response = {
            "sql": drafted.sql,
            "reasoning": drafted.reasoning,
            "confidence": drafted.confidence,
            "source": drafted.source,
            "result": None,
        }
        if request.execute:
            response["result"] = execute_read_query(drafted.sql)
        return response
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/query")
def query(request: QueryRequest) -> dict:
    if not is_safe_read_query(request.sql):
        raise HTTPException(
            status_code=400,
            detail="Only read-only SELECT or WITH queries are allowed.",
        )

    try:
        return execute_read_query(request.sql)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

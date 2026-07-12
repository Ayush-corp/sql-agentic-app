import logging

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from app.agent.database import execute_read_query, get_schema_snapshot
from app.agent.sql_agent import answer_question, is_safe_read_query
from app.backend.agentcore_client import invoke_agentcore
from app.backend.config import settings
from app.shared.models import AskRequest, AskResponse, HealthResponse, QueryRequest

app = FastAPI(
    title="SQL Analyst Agent Backend",
    version="0.2.0",
    root_path=settings.backend_root_path,
)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("sql_analyst_backend")


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def backend_home() -> str:
    root_path = settings.backend_root_path.rstrip("/")
    docs_url = f"{root_path}/docs" if root_path else "/docs"
    openapi_url = f"{root_path}/openapi.json" if root_path else "/openapi.json"
    health_url = f"{root_path}/health" if root_path else "/health"
    schema_url = f"{root_path}/schema" if root_path else "/schema"
    return f"""
    <!doctype html>
    <html>
      <head>
        <title>SQL Analyst Agent Backend</title>
        <style>
          body {{ font-family: system-ui, sans-serif; margin: 40px; line-height: 1.5; }}
          code {{ background: #f2f4f7; padding: 2px 6px; border-radius: 4px; }}
          li {{ margin: 8px 0; }}
        </style>
      </head>
      <body>
        <h1>SQL Analyst Agent Backend</h1>
        <p>FastAPI is running behind the same Lightsail container proxy.</p>
        <ul>
          <li><a href="{docs_url}">Swagger UI</a> <code>{docs_url}</code></li>
          <li><a href="{openapi_url}">OpenAPI JSON</a> <code>{openapi_url}</code></li>
          <li><a href="{health_url}">Health</a> <code>{health_url}</code></li>
          <li><a href="{schema_url}">Schema</a> <code>{schema_url}</code></li>
        </ul>
      </body>
    </html>
    """


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    logger.info("health check mode=%s env=%s", settings.app_mode, settings.app_env)
    if settings.app_mode == "aws" and settings.agent_runtime_arn:
        provider = "agentcore"
    elif settings.app_mode == "aws":
        provider = "bedrock-direct"
    else:
        provider = "bedrock-local-config"

    return HealthResponse(
        ok=True,
        mode=settings.app_mode,
        environment=settings.app_env,
        agentcore_enabled=settings.app_mode == "aws" and bool(settings.agent_runtime_arn),
        model_provider=provider,
        bedrock_model_id=settings.bedrock_model_id if settings.app_mode == "aws" else None,
    )


@app.get("/schema")
def schema() -> dict:
    logger.info("schema requested")
    return {"tables": get_schema_snapshot()}


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest) -> AskResponse:
    try:
        logger.info(
            "ask requested mode=%s execute=%s question=%s",
            settings.app_mode,
            request.execute,
            request.question,
        )
        if settings.app_mode == "aws" and settings.agent_runtime_arn:
            return invoke_agentcore(request)
        return answer_question(request)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/health", response_model=HealthResponse)
def legacy_health() -> HealthResponse:
    return health()


@app.get("/api/schema")
def legacy_schema() -> dict:
    return schema()


@app.post("/api/ask", response_model=AskResponse)
def legacy_ask(request: AskRequest) -> AskResponse:
    return ask(request)


@app.post("/api/query")
def legacy_query(request: QueryRequest) -> dict:
    logger.info("legacy query requested")
    if not is_safe_read_query(request.sql):
        raise HTTPException(
            status_code=400,
            detail="Only read-only SELECT or WITH queries are allowed.",
        )
    try:
        return execute_read_query(request.sql)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

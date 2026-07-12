import json
import re
from dataclasses import dataclass

import boto3
from botocore.exceptions import ClientError

from app.agent.config import settings
from app.agent.database import execute_read_query, format_schema_for_prompt, get_schema_snapshot
from app.shared.models import AskRequest, AskResponse

READ_ONLY_PATTERN = re.compile(r"^\s*(select|with)\b", re.IGNORECASE | re.DOTALL)
BLOCKED_PATTERN = re.compile(
    r"\b(insert|update|delete|drop|alter|truncate|create|replace|grant|revoke|attach|detach|vacuum|pragma)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class DraftedQuery:
    sql: str
    reasoning: str
    confidence: str
    source: str = "bedrock"


def answer_question(request: AskRequest) -> AskResponse:
    schema = get_schema_snapshot()
    try:
        drafted = draft_sql_with_bedrock(request.question, schema)
    except ClientError as exc:
        if not _is_bedrock_quota_error(exc):
            raise
        drafted = draft_sql_with_fallback(request.question)

    result = execute_read_query(drafted.sql) if request.execute else None
    return AskResponse(
        sql=drafted.sql,
        reasoning=drafted.reasoning,
        confidence=drafted.confidence,
        source=drafted.source,
        result=result,
    )


def draft_sql_with_fallback(question: str) -> DraftedQuery:
    normalized_question = question.lower()

    if "top" in normalized_question and "customer" in normalized_question:
        sql = """
SELECT
    c.name AS customer_name,
    ROUND(SUM(oi.quantity * oi.unit_price * (1 - o.discount_pct)), 2) AS total_order_amount
FROM customers c
JOIN orders o ON o.customer_id = c.id
JOIN order_items oi ON oi.order_id = o.id
GROUP BY c.id, c.name
ORDER BY total_order_amount DESC
LIMIT 5
"""
        return DraftedQuery(
            sql=_normalize_sql(sql),
            reasoning=(
                "Bedrock quota was exhausted, so a built-in safe query was used "
                "for the demo top-customer revenue question."
            ),
            confidence="medium",
            source="fallback",
        )

    if "count" in normalized_question and "customer" in normalized_question:
        return DraftedQuery(
            sql="SELECT COUNT(*) AS customer_count FROM customers",
            reasoning=(
                "Bedrock quota was exhausted, so a built-in safe query was used "
                "for the demo customer count question."
            ),
            confidence="medium",
            source="fallback",
        )

    raise ValueError("Bedrock quota was exhausted and no safe fallback query matched.")


def draft_sql_with_bedrock(question: str, schema: list[dict]) -> DraftedQuery:
    client = boto3.client("bedrock-runtime", region_name=settings.aws_region)
    response = client.converse(
        modelId=settings.bedrock_model_id,
        messages=[
            {
                "role": "user",
                "content": [{"text": _build_sql_prompt(question, schema)}],
            }
        ],
        inferenceConfig={"maxTokens": 900, "temperature": 0.1},
    )
    text = response["output"]["message"]["content"][0]["text"].strip()
    data = json.loads(_extract_json_object(text))
    sql = _normalize_sql(str(data.get("sql", "")))

    if not is_safe_read_query(sql):
        raise ValueError("Generated SQL was rejected by read-only safety checks.")

    return DraftedQuery(
        sql=sql,
        reasoning=str(data.get("reasoning", "Generated with Amazon Bedrock.")),
        confidence=str(data.get("confidence", "medium")),
    )


def _is_bedrock_quota_error(exc: ClientError) -> bool:
    error = exc.response.get("Error", {})
    message = str(error.get("Message", "")).lower()
    return error.get("Code") == "ThrottlingException" and "tokens per day" in message


def is_safe_read_query(sql: str) -> bool:
    compact_sql = sql.strip().rstrip(";")
    return bool(READ_ONLY_PATTERN.search(compact_sql)) and not BLOCKED_PATTERN.search(
        compact_sql
    )


def _build_sql_prompt(question: str, schema: list[dict]) -> str:
    return (
        "You are a senior data analyst. Generate exactly one read-only SQLite SQL "
        "query for the user's question.\n\n"
        "Rules:\n"
        "- Use only the provided schema.\n"
        "- Return only valid JSON with keys: sql, reasoning, confidence.\n"
        "- Do not include markdown.\n"
        "- Do not generate INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, PRAGMA, or VACUUM.\n"
        "- Prefer explicit JOINs and clear aliases.\n"
        "- Limit exploratory row listings to 100 rows.\n\n"
        f"Schema:\n{format_schema_for_prompt(schema)}\n\n"
        f"Question: {question}"
    )


def _extract_json_object(text: str) -> str:
    if text.startswith("{") and text.endswith("}"):
        return text

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("Bedrock response did not contain a JSON object.")
    return text[start : end + 1]


def _normalize_sql(sql: str) -> str:
    return sql.strip().rstrip(";")

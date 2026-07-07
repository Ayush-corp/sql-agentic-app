import json
import re
from dataclasses import dataclass

from openai import OpenAI

from app.config import settings
from app.database import format_schema_for_prompt

READ_ONLY_PATTERN = re.compile(r"^\s*(select|with)\b", re.IGNORECASE | re.DOTALL)
BLOCKED_PATTERN = re.compile(
    r"\b(insert|update|delete|drop|alter|truncate|create|replace|grant|revoke|attach|detach|vacuum|pragma)\b",
    re.IGNORECASE,
)


@dataclass
class DraftedQuery:
    sql: str
    reasoning: str
    confidence: str
    source: str


def is_safe_read_query(sql: str) -> bool:
    compact_sql = sql.strip().rstrip(";")
    if not READ_ONLY_PATTERN.search(compact_sql):
        return False
    if BLOCKED_PATTERN.search(compact_sql):
        return False
    return True


def draft_sql(question: str, schema: list[dict]) -> DraftedQuery:
    if settings.openai_api_key:
        return _draft_with_openai(question, schema)
    return _draft_with_rules(question, schema)


def _draft_with_openai(question: str, schema: list[dict]) -> DraftedQuery:
    client = OpenAI(api_key=settings.openai_api_key)
    prompt = (
        "You are a senior data analyst. Generate exactly one read-only SQL query "
        "for the user's question. Use only the provided schema. Return JSON with "
        "keys sql, reasoning, confidence. Do not include markdown.\n\n"
        f"Schema:\n{format_schema_for_prompt(schema)}\n\n"
        f"Question: {question}"
    )

    response = client.chat.completions.create(
        model=settings.openai_model,
        messages=[
            {
                "role": "system",
                "content": "You write safe analytical SQL. Never write mutating SQL.",
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.1,
    )

    content = response.choices[0].message.content or "{}"
    payload = json.loads(content)
    sql = str(payload.get("sql", "")).strip()
    if not is_safe_read_query(sql):
        raise ValueError("Generated SQL was rejected by the read-only safety checks.")

    return DraftedQuery(
        sql=sql.rstrip(";"),
        reasoning=str(payload.get("reasoning", "Generated from the database schema.")),
        confidence=str(payload.get("confidence", "medium")),
        source="openai",
    )


def _draft_with_rules(question: str, schema: list[dict]) -> DraftedQuery:
    lower_question = question.lower()
    table_names = [table["name"] for table in schema]
    if not table_names:
        return DraftedQuery(
            sql="SELECT 'No tables found' AS message",
            reasoning="The connected database has no visible tables.",
            confidence="high",
            source="rules",
        )

    matched_table = next(
        (table for table in table_names if table.lower() in lower_question),
        table_names[0],
    )

    if any(word in lower_question for word in ["count", "how many", "number of"]):
        sql = f'SELECT COUNT(*) AS row_count FROM "{matched_table}"'
        reasoning = f"Counted rows from the most relevant table, {matched_table}."
    elif any(word in lower_question for word in ["sample", "show", "list", "rows"]):
        sql = f'SELECT * FROM "{matched_table}" LIMIT 50'
        reasoning = f"Returned a small sample from {matched_table}."
    else:
        sql = f'SELECT * FROM "{matched_table}" LIMIT 25'
        reasoning = (
            "OpenAI is not configured yet, so the local fallback returned a safe "
            f"preview query for {matched_table}."
        )

    return DraftedQuery(
        sql=sql,
        reasoning=reasoning,
        confidence="low" if "OpenAI is not configured" in reasoning else "medium",
        source="rules",
    )

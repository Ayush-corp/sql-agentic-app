from collections.abc import Iterable
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine

from app.agent.config import settings


def _ensure_sqlite_parent(database_url: str) -> None:
    if not database_url.startswith("sqlite:///"):
        return

    db_path = database_url.replace("sqlite:///", "", 1)
    if db_path and db_path != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)


_ensure_sqlite_parent(settings.database_url)
engine: Engine = create_engine(settings.database_url, pool_pre_ping=True)


def get_schema_snapshot() -> list[dict[str, Any]]:
    inspector = inspect(engine)
    tables: list[dict[str, Any]] = []

    with engine.connect() as connection:
        for table_name in inspector.get_table_names():
            columns = [
                {
                    "name": column["name"],
                    "type": str(column["type"]),
                    "nullable": column.get("nullable", True),
                }
                for column in inspector.get_columns(table_name)
            ]
            row_count = connection.execute(
                text(f'SELECT COUNT(*) FROM "{table_name}"')
            ).scalar_one()
            tables.append(
                {
                    "name": table_name,
                    "columns": columns,
                    "row_count": row_count,
                }
            )

    return tables


def execute_read_query(sql: str) -> dict[str, Any]:
    with engine.connect() as connection:
        result = connection.execute(text(sql))
        rows = [dict(row._mapping) for row in result.fetchmany(200)]
        return {
            "columns": list(result.keys()),
            "rows": rows,
            "row_count": len(rows),
            "truncated": len(rows) == 200,
        }


def format_schema_for_prompt(schema: Iterable[dict[str, Any]]) -> str:
    lines: list[str] = []
    for table in schema:
        column_text = ", ".join(
            f"{column['name']} {column['type']}" for column in table["columns"]
        )
        lines.append(f"{table['name']}({column_text})")
    return "\n".join(lines)

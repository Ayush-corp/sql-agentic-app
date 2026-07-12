import os
import sys
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.shared.constants import DEFAULT_BACKEND_URL
from app.shared.utils import normalize_base_url


BACKEND_URL = normalize_base_url(os.getenv("BACKEND_URL", DEFAULT_BACKEND_URL))
BACKEND_LABEL = os.getenv(
    "PUBLIC_BACKEND_LABEL",
    "Internal FastAPI backend in the same container",
)
PUBLIC_BACKEND_PATH = os.getenv("PUBLIC_BACKEND_PATH", "/backend")
APP_MODE = os.getenv("APP_MODE", "local")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/demo.db")

st.set_page_config(page_title="SQL Analyst Agent", layout="wide")
st.title("SQL Analyst Agent")

if "flow_logs" not in st.session_state:
    st.session_state.flow_logs = []


def log_step(message: str) -> None:
    st.session_state.flow_logs.append(message)
    st.session_state.flow_logs = st.session_state.flow_logs[-12:]


def load_schema() -> list[dict]:
    log_step("UI -> internal FastAPI /schema")
    response = requests.get(f"{BACKEND_URL}/schema", timeout=10)
    response.raise_for_status()
    tables = response.json()["tables"]
    log_step(f"FastAPI /schema -> {len(tables)} tables")
    return tables


with st.sidebar:
    st.caption("Single-container deployment")
    st.write(f"Mode: `{APP_MODE}`")
    st.write("Public UI: `Streamlit :8501`")
    st.write(f"Backend: `{BACKEND_LABEL}`")
    st.write(f"Internal backend URL: `{BACKEND_URL}`")
    st.write("Database: `SQLite`")
    if st.button("Check backend"):
        log_step("UI -> internal FastAPI /health")
        health = requests.get(f"{BACKEND_URL}/health", timeout=10)
        health.raise_for_status()
        log_step("FastAPI /health -> OK")
        st.json(health.json())

st.info(
    "This public page is Streamlit. The FastAPI backend is running inside the "
    "same Lightsail container and is not exposed as a separate public app."
)

col1, col2, col3 = st.columns(3)
col1.metric("Frontend", "Streamlit", "public :8501")
col2.metric("Backend", "FastAPI", "internal :8000")
col3.metric("Database", "SQLite", "container file")

with st.container(border=True):
    st.subheader("Deployment Details")
    details_col_1, details_col_2, details_col_3 = st.columns(3)
    details_col_1.write("Public app")
    details_col_1.code("Streamlit via Nginx :8501", language="text")
    details_col_2.write("Backend")
    details_col_2.code("FastAPI via /backend", language="text")
    details_col_3.write("Database")
    details_col_3.code("SQLite seeded on startup", language="text")

    link_col_1, link_col_2, link_col_3 = st.columns(3)
    link_col_1.link_button("Backend Home", f"{PUBLIC_BACKEND_PATH}/")
    link_col_2.link_button("Swagger UI", f"{PUBLIC_BACKEND_PATH}/docs")
    link_col_3.link_button("OpenAPI JSON", f"{PUBLIC_BACKEND_PATH}/openapi.json")

    st.caption(
        f"Internal backend URL used by Streamlit: {BACKEND_URL} | "
        f"Mode: {APP_MODE} | Database URL: {DATABASE_URL}"
    )

    try:
        health = requests.get(f"{BACKEND_URL}/health", timeout=5).json()
        st.caption(
            f"Model provider: {health.get('model_provider')} | "
            f"Bedrock model: {health.get('bedrock_model_id') or 'n/a'}"
        )
    except Exception:
        st.caption("Model provider: backend health unavailable")

main_col, schema_col = st.columns([2.2, 1], gap="large")

with main_col:
    question = st.text_area(
        "Ask a data question",
        value="revenue by region",
        height=110,
    )
    execute = st.toggle("Run generated SQL", value=True)

    st.caption("Try: revenue by region, monthly revenue trend, top products, campaign performance, support tickets by segment")

    if st.button("Ask", type="primary"):
        try:
            log_step("User -> Streamlit question submitted")
            log_step("Streamlit -> FastAPI POST /ask")
            response = requests.post(
                f"{BACKEND_URL}/ask",
                json={"question": question, "execute": execute},
                timeout=60,
            )
            response.raise_for_status()
            log_step("FastAPI -> SQL agent")
            payload = response.json()
            log_step(f"SQL agent -> generated {payload['source']} query")

            st.subheader("SQL")
            st.code(payload["sql"], language="sql")
            st.caption(
                f"{payload['reasoning']} Confidence: {payload['confidence']}. Source: {payload['source']}."
            )

            result = payload.get("result")
            if result and result.get("rows"):
                log_step(f"SQLite -> returned {result['row_count']} row(s)")
                st.subheader("Results")
                st.dataframe(pd.DataFrame(result["rows"]), use_container_width=True)
            elif execute:
                log_step("SQLite -> query returned no rows")
                st.info("Query ran successfully but returned no rows.")
        except Exception as exc:
            log_step(f"Error -> {exc}")
            st.error(str(exc))

    st.subheader("Request Flow")
    st.code(
        "\n".join(st.session_state.flow_logs)
        or "No requests yet. Click Ask or Check backend.",
        language="text",
    )

with schema_col:
    with st.container(border=True):
        st.subheader("Deployment Details")
        st.write("Public entrypoint: `Nginx :8501`")
        st.write("Frontend route: `/` -> `Streamlit :8502`")
        st.write(f"Backend: `{BACKEND_LABEL}`")
        st.write("Backend route: `/backend/*` -> `FastAPI :8000`")
        st.write(f"Public backend docs: `{PUBLIC_BACKEND_PATH}/docs`")
        st.write(f"Internal backend: `{BACKEND_URL}`")
        st.write(f"Mode: `{APP_MODE}`")
        st.write(f"Database URL: `{DATABASE_URL}`")

    with st.container(border=True):
        st.subheader("Database Schema")
        st.caption("Live from FastAPI `/schema`")
        if st.button("Refresh schema", use_container_width=True):
            st.session_state.pop("schema", None)

        try:
            if "schema" not in st.session_state:
                st.session_state.schema = load_schema()

            total_rows = sum(table.get("row_count", 0) for table in st.session_state.schema)
            metric_col_1, metric_col_2 = st.columns(2)
            metric_col_1.metric("Tables", len(st.session_state.schema))
            metric_col_2.metric("Rows", total_rows)

            for table in st.session_state.schema:
                label = f"{table['name']} ({table.get('row_count', 0)} rows)"
                expanded = table["name"] in {"orders", "order_items", "customers"}
                with st.expander(label, expanded=expanded):
                    columns = pd.DataFrame(
                        [
                            {
                                "column": column["name"],
                                "type": column["type"],
                                "nullable": column["nullable"],
                            }
                            for column in table["columns"]
                        ]
                    )
                    st.dataframe(columns, hide_index=True, use_container_width=True)
        except Exception as exc:
            st.error(f"Could not load schema: {exc}")

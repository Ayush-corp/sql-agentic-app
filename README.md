# SQL Analyst Agent

Single-container SQL analyst app for AWS Lightsail:

- Public Nginx entrypoint on port `8501`
- Streamlit UI behind `/`
- FastAPI backend behind `/backend`
- SQLite demo database seeded at startup
- Production SQL generation through Amazon Bedrock Amazon Nova Micro
- Optional Bedrock AgentCore runtime when `AGENT_RUNTIME_ARN` is set

## Architecture

```mermaid
flowchart TD
    Browser["Browser"] --> Proxy["Nginx :8501"]
    Proxy --> UI["/ -> Streamlit 127.0.0.1:8502"]
    Proxy --> API["/backend -> FastAPI 127.0.0.1:8000"]
    UI --> API
    API --> Runtime{"Runtime"}
    Runtime -->|"direct"| Bedrock["Amazon Nova Micro via Bedrock"]
    Runtime -->|"AGENT_RUNTIME_ARN"| AgentCore["Bedrock AgentCore Runtime"]
    Bedrock --> Agent["SQL agent"]
    AgentCore --> Agent
    Agent --> DB["SQLite demo.db"]
```

## Key URLs

```text
Frontend:
https://sql-agentic-app.28ezxrbxjwkq2.ap-south-1.cs.amazonlightsail.com/

Backend home:
https://sql-agentic-app.28ezxrbxjwkq2.ap-south-1.cs.amazonlightsail.com/backend/

Swagger:
https://sql-agentic-app.28ezxrbxjwkq2.ap-south-1.cs.amazonlightsail.com/backend/docs

Health:
https://sql-agentic-app.28ezxrbxjwkq2.ap-south-1.cs.amazonlightsail.com/backend/health
```

## Layout

```text
app/frontend/streamlit_app.py       UI
app/backend/main.py                 FastAPI API
app/backend/agentcore_client.py     Optional AgentCore invocation
app/agent/sql_agent.py              Bedrock SQL agent
app/agent/database.py               Schema and read-only query execution
app/shared/                         Pydantic models/helpers
database/schema.sql                 SQLite schema
database/seed_local.py              Demo data seed
deploy/nginx.conf                   / and /backend proxy
scripts/start_single_container.sh   Container entrypoint
scripts/deploy_lightsail_single_container.ps1
scripts/cleanup_aws_resources.ps1
Dockerfile.single
Dockerfile.agentcore
requirements-agentcore.txt
```

## Local Run

```powershell
cd "C:\Users\Anshi\OneDrive\Documents\AI\sql_agentic_app"
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python database\seed_local.py
```

Terminal 1:

```powershell
$env:APP_MODE="aws"
$env:AWS_REGION="ap-south-1"
$env:DATABASE_URL="sqlite:///./data/demo.db"
python -m uvicorn app.backend.main:app --host 127.0.0.1 --port 8000 --reload
```

Terminal 2:

```powershell
$env:BACKEND_URL="http://127.0.0.1:8000"
streamlit run app/frontend/streamlit_app.py --server.port 8501
```

## AWS Deploy

Attach these IAM permissions first:

```text
docs/lightsail-deploy-iam-policy.json
docs/bedrock-direct-iam-policy.json
```

Deploy with direct Bedrock model calls:

```powershell
cd "C:\Users\Anshi\OneDrive\Documents\AI\sql_agentic_app"

$env:AWS_REGION="ap-south-1"
$env:AWS_ACCOUNT_ID="116934094160"
$env:SERVICE_NAME="sql-agentic-app"
$env:CONTAINER_POWER="nano"
$env:CONTAINER_SCALE="1"
$env:APP_MODE="aws"
$env:BEDROCK_MODEL_ID="amazon.nova-micro-v1:0"
$env:AWS_ACCESS_KEY_ID="..."
$env:AWS_SECRET_ACCESS_KEY="..."

powershell.exe -ExecutionPolicy Bypass -File .\scripts\deploy_lightsail_single_container.ps1
```

Deploy with AgentCore instead:

```powershell
$env:APP_MODE="aws"
$env:AGENT_RUNTIME_ARN="arn:aws:bedrock-agentcore:..."
powershell.exe -ExecutionPolicy Bypass -File .\scripts\deploy_lightsail_single_container.ps1
```

AgentCore runtime deployment details:

```text
docs/agentcore-deploy.md
scripts/deploy_agentcore_runtime.ps1
Dockerfile.agentcore
```

To get the AgentCore runtime ARN after deployment:

```powershell
agentcore status
```

Copy the value that looks like:

```text
arn:aws:bedrock-agentcore:REGION:ACCOUNT_ID:runtime/...
```

## Environment

| Name | Notes |
| --- | --- |
| `APP_MODE` | Use `aws` for Bedrock-backed SQL generation |
| `AWS_REGION` | Bedrock/Lightsail region |
| `BEDROCK_MODEL_ID` | Amazon Nova Micro model ID |
| `AGENT_RUNTIME_ARN` | Optional; when set, backend uses AgentCore |
| `DATABASE_URL` | SQLite database URL |
| `SEED_SQLITE_ON_START` | Reseeds demo DB on container start |
| `BACKEND_ROOT_PATH` | `/backend` for public proxy |

## Cleanup

Dry run:

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\scripts\cleanup_aws_resources.ps1
```

Delete this app's Lightsail service:

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\scripts\cleanup_aws_resources.ps1 -Execute
```

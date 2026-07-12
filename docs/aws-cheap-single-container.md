# Cheap AWS Single-Container Deployment

This path deploys the Streamlit frontend and FastAPI backend in one public AWS Lightsail container service. It avoids RDS and uses SQLite inside the container filesystem.

## Your Current Inputs

```text
AWS_REGION=ap-south-1
AWS_ACCOUNT_ID=116934094160
Bedrock Claude Haiku enabled=no
AgentCore Runtime ARN=no
SQLite on instance/container disk=yes
LLM provider=Bedrock only
```

## Cost Notes

- Lightsail container service is the simplest one-container managed option.
- Use `CONTAINER_POWER=nano` and `CONTAINER_SCALE=1` for the cheapest managed container setting.
- RDS is intentionally avoided.
- Bedrock and AgentCore usage are separate AWS charges.
- SQLite inside a container is cheap, but it is not durable across container replacement. For Phase 1 demos, that is acceptable. For more persistence at still-low cost, move this same container to a small Lightsail VM and mount `/app/data` from disk.

## Bedrock Prerequisites

Before `APP_MODE=aws` can work:

1. Enable Claude Haiku model access in Amazon Bedrock for `ap-south-1`, or choose a region where your account has model access.
2. Deploy the SQL agent to Bedrock AgentCore.
3. Export the returned `AGENT_RUNTIME_ARN`.

Until those are ready, deploy with:

```bash
export APP_MODE=local
```

That keeps the app live with SQLite and the simple local SQL generator.

## Deploy

Make sure IAM user `sql-analyst-app` has the permissions in `docs/lightsail-deploy-iam-policy.json`.

From the repository root:

```powershell
$env:AWS_REGION="ap-south-1"
$env:AWS_ACCOUNT_ID="116934094160"
$env:SERVICE_NAME="sql-agentic-app"
$env:CONTAINER_POWER="nano"
$env:CONTAINER_SCALE="1"
$env:APP_MODE="local"

.\scripts\deploy_lightsail_single_container.ps1
```

When AgentCore is ready:

```powershell
$env:APP_MODE="aws"
$env:AGENT_RUNTIME_ARN="arn:aws:bedrock-agentcore:..."
$env:BEDROCK_MODEL_ID="anthropic.claude-3-haiku-20240307-v1:0"

.\scripts\deploy_lightsail_single_container.ps1
```

The container reseeds SQLite on startup by default through `SEED_SQLITE_ON_START=true`, so redeploying updates the AWS demo database to the current schema and records.

## Local Docker Test

```bash
docker build -f Dockerfile.single -t sql-agentic-app-single .
docker run --rm -p 8501:8501 \
  -e APP_MODE=local \
  -e DATABASE_URL=sqlite:////app/data/demo.db \
  sql-agentic-app-single
```

Open:

```text
http://localhost:8501
```

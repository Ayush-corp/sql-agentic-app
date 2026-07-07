# SQL Analyst Agent

A small AWS-ready app for asking questions about a SQL database, reviewing generated SQL, and running read-only analysis from a clean web UI.

## What is included

- FastAPI backend serving both API endpoints and the static UI
- SQLite support out of the box, with SQLAlchemy database URLs for Postgres/MySQL-compatible deployments
- Optional OpenAI-powered SQL generation through `OPENAI_API_KEY`
- Safe query guardrails that allow only read-only `SELECT`/`WITH` statements
- Dockerfile suitable for AWS App Runner, ECS, or Elastic Beanstalk

## Local setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts\seed_demo_db.py
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000`.

## Environment variables

| Name | Required | Default | Notes |
| --- | --- | --- | --- |
| `DATABASE_URL` | No | `sqlite:///./data/demo.db` | SQLAlchemy database URL |
| `OPENAI_API_KEY` | No | empty | Enables LLM-generated SQL |
| `OPENAI_MODEL` | No | `gpt-4.1-mini` | Model used for SQL drafting |
| `APP_ENV` | No | `local` | Displayed in health checks |

## Deploy to AWS

1. Build and push the image to ECR.
2. Create an App Runner or ECS service from the image.
3. Set `DATABASE_URL`, `OPENAI_API_KEY`, and `OPENAI_MODEL` as service environment variables.
4. Attach the service to your VPC if the database is private.
5. Restrict inbound access and add auth before using production data.

For a first AWS deployment, App Runner is the smallest operational footprint. ECS Fargate is a better fit when you need VPC-heavy networking, private subnets, or custom scaling policies.

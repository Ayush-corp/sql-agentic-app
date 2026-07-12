# Bedrock AgentCore Runtime Deployment

This deploys the SQL agent runtime separately from the Lightsail web app.

The web app still runs in one Lightsail container:

```text
Streamlit + FastAPI + SQLite
```

When `AGENT_RUNTIME_ARN` is set, FastAPI calls AgentCore instead of calling Bedrock directly.

## Prerequisites

1. Enable Amazon Nova Micro in Bedrock.
2. Install/configure AWS CLI.
3. Install Node.js and the current AgentCore CLI:

```powershell
npm install -g @aws/agentcore
```

If you previously installed the old Python starter toolkit, you can remove it:

```powershell
pip uninstall bedrock-agentcore-starter-toolkit
```

If you already configured an agent with the old toolkit, import it with:

```powershell
agentcore.cmd create --project-name sqlanalystagent --no-agent --output-dir .agentcore_project --skip-git --skip-python-setup --skip-install --json
cd .agentcore_project\sqlanalystagent
agentcore.cmd import --source ..\..\.bedrock_agentcore.yaml -y
```
4. Create an AgentCore execution role with the permissions in:

```text
docs/agentcore-runtime-iam-policy.json
```

5. Attach the deploy-user permissions in:

```text
docs/agentcore-deploy-user-iam-policy.json
```

The deploy user needs more permissions than the runtime role because the AgentCore CLI creates or checks Memory, ECR, CodeBuild, IAM, and CloudWatch Logs resources during launch.

Prefer a customer-managed IAM policy instead of an inline user policy. Inline policies have a small per-user character limit and can fail once the user already has other inline permissions.

```powershell
aws iam create-policy `
  --policy-name SqlAnalystAgentCoreDeployPolicy `
  --policy-document file://docs/agentcore-deploy-user-iam-policy.json

aws iam attach-user-policy `
  --user-name sql-analyst-app `
  --policy-arn arn:aws:iam::116934094160:policy/SqlAnalystAgentCoreDeployPolicy
```

## Deploy Runtime

```powershell
cd "C:\Users\Anshi\OneDrive\Documents\AI\sql_agentic_app"

$env:AWS_REGION="ap-south-1"
$env:AWS_PROFILE="agentcore-deploy"
$env:AGENTCORE_AGENT_NAME="sql_analyst_agent"
$env:BEDROCK_MODEL_ID="apac.amazon.nova-micro-v1:0"
$env:DATABASE_URL="sqlite:////app/data/demo.db"

powershell.exe -ExecutionPolicy Bypass -File .\scripts\deploy_agentcore_runtime.ps1 -InstallToolkit -FreshProject
```

If the `agentcore-deploy` profile does not exist yet, create it from your own PowerShell window first:

```powershell
aws configure set region ap-south-1 --profile agentcore-deploy
aws login --profile agentcore-deploy
```

The script creates a disposable new-CLI wrapper project under `.agentcore_project\sqlanalystagent`, imports the starter-toolkit `.bedrock_agentcore.yaml`, and deploys from there. `-FreshProject` moves the old generated wrapper into your temp folder and recreates it cleanly.
The first deploy also installs the generated CDK project's npm dependencies under `.agentcore_project\sqlanalystagent\agentcore\cdk\node_modules`; this is required for `tsc` and `cdk`.
The execution role is imported from `.bedrock_agentcore.yaml`. If you want to override it, set:

```powershell
$env:AGENTCORE_EXECUTION_ROLE_ARN="arn:aws:iam::116934094160:role/YOUR_AGENTCORE_ROLE"
```

Copy the runtime ARN from the script output. You can also rerun:

```powershell
agentcore status
```

If your AgentCore CLI prints JSON, look for a field named like:

```text
agentRuntimeArn
runtimeArn
agentArn
```

It should look similar to:

```text
arn:aws:bedrock-agentcore:REGION:ACCOUNT_ID:runtime/...
```

## Connect Lightsail App To AgentCore

```powershell
$env:APP_MODE="aws"
$env:AGENT_RUNTIME_ARN="arn:aws:bedrock-agentcore:..."
$env:AWS_REGION="ap-south-1"
$env:AWS_ACCESS_KEY_ID="..."
$env:AWS_SECRET_ACCESS_KEY="..."

powershell.exe -ExecutionPolicy Bypass -File .\scripts\deploy_lightsail_single_container.ps1
```

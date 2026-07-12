param(
    [string]$AwsRegion = $env:AWS_REGION,
    [string]$AgentName = $env:AGENTCORE_AGENT_NAME,
    [string]$AgentCoreProjectName = $env:AGENTCORE_PROJECT_NAME,
    [string]$AgentCoreProjectRoot = $env:AGENTCORE_PROJECT_ROOT,
    [string]$ExecutionRoleArn = $env:AGENTCORE_EXECUTION_ROLE_ARN,
    [string]$AwsProfile = $env:AWS_PROFILE,
    [string]$BedrockModelId = $env:BEDROCK_MODEL_ID,
    [string]$DatabaseUrl = $env:DATABASE_URL,
    [switch]$InstallToolkit,
    [switch]$FreshProject
)

if (-not $AwsRegion) { $AwsRegion = "ap-south-1" }
if (-not $AgentName) { $AgentName = "sql_analyst_agent" }
if (-not $AgentCoreProjectName) { $AgentCoreProjectName = "sqlanalystagent" }
if (-not $AgentCoreProjectRoot) { $AgentCoreProjectRoot = ".agentcore_project" }

if ($AgentName -notmatch '^[A-Za-z][A-Za-z0-9_]{0,47}$') {
    throw "Invalid AgentCore agent name '$AgentName'. Use 1-48 letters, numbers, or underscores, starting with a letter. Example: sql_analyst_agent"
}
if ($AgentCoreProjectName -notmatch '^[A-Za-z][A-Za-z0-9]{0,22}$') {
    throw "Invalid AgentCore project name '$AgentCoreProjectName'. Use 1-23 letters/numbers, starting with a letter. Example: sqlanalystagent"
}
if (-not $BedrockModelId) { $BedrockModelId = "apac.amazon.nova-micro-v1:0" }
if (-not $DatabaseUrl) { $DatabaseUrl = "sqlite:////app/data/demo.db" }

$env:AGENTCORE_SUPPRESS_RECOMMENDATION = "1"

function Move-DirectoryAsideFast {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    if (-not (Test-Path $Path)) {
        return
    }

    $resolvedTarget = (Resolve-Path -LiteralPath $Path).Path
    $workspaceRoot = (Get-Location).Path
    if (-not $resolvedTarget.StartsWith($workspaceRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to move path outside workspace: $resolvedTarget"
    }

    $staleRoot = Join-Path $env:TEMP "sql-agentcore-stale-runtime-packages"
    New-Item -ItemType Directory -Force -Path $staleRoot | Out-Null
    $stalePath = Join-Path $staleRoot ("{0}-{1}" -f (Split-Path -Leaf $resolvedTarget), (Get-Date -Format "yyyyMMddHHmmss"))

    Move-Item -LiteralPath $resolvedTarget -Destination $stalePath -Force
    if ($LASTEXITCODE -ne 0 -and (Test-Path $resolvedTarget)) {
        throw "Could not move stale runtime package aside: $resolvedTarget"
    }

    Write-Host "  moved old runtime package to: $stalePath"
}

Write-Host "AgentCore deployment"
Write-Host "  region: $AwsRegion"
Write-Host "  agent: $AgentName"
Write-Host "  project: $AgentCoreProjectName"
if ($AwsProfile) { Write-Host "  profile: $AwsProfile" }
Write-Host "  model: $BedrockModelId"
Write-Host "  database: $DatabaseUrl"

if ($AwsProfile) {
    $env:AWS_PROFILE = $AwsProfile
}

aws sts get-caller-identity --output table
if ($LASTEXITCODE -ne 0) { throw "AWS CLI is not authenticated. Run aws configure first." }

if ($InstallToolkit) {
    Write-Host "Installing AgentCore runtime package..."
    python -m pip install --upgrade bedrock-agentcore
    if ($LASTEXITCODE -ne 0) { throw "Could not install bedrock-agentcore package." }

    $existingAgentCoreCli = Get-Command agentcore.cmd -ErrorAction SilentlyContinue
    if (-not $existingAgentCoreCli) {
        $existingAgentCoreCli = Get-Command agentcore -ErrorAction SilentlyContinue
    }

    if ($existingAgentCoreCli) {
        Write-Host "AgentCore CLI already installed: $($existingAgentCoreCli.Source)"
    }
    else {
        $npmCommand = Get-Command npm.cmd -ErrorAction SilentlyContinue
        if (-not $npmCommand) { $npmCommand = Get-Command npm -ErrorAction SilentlyContinue }
        if (-not $npmCommand) {
            throw "npm was not found. Install Node.js, then run: npm install -g @aws/agentcore"
        }

        Write-Host "Installing current AgentCore CLI..."
        & $npmCommand.Source install -g @aws/agentcore
        if ($LASTEXITCODE -ne 0) { throw "Could not install @aws/agentcore CLI." }
    }
}

$agentcoreCommand = Get-Command agentcore -ErrorAction SilentlyContinue
$agentcoreCmdCommand = Get-Command agentcore.cmd -ErrorAction SilentlyContinue
if ($agentcoreCmdCommand) {
    $AgentCoreCli = $agentcoreCmdCommand.Source
}
elseif ($agentcoreCommand) {
    $AgentCoreCli = $agentcoreCommand.Source
}
else {
    throw "AgentCore CLI not found. Rerun with -InstallToolkit or install it with: npm install -g @aws/agentcore"
}

if ($ExecutionRoleArn) {
    $env:AGENTCORE_EXECUTION_ROLE_ARN = $ExecutionRoleArn
}
else {
    Write-Host "  execution role: imported from .bedrock_agentcore.yaml"
}

$env:AWS_REGION = $AwsRegion
$env:APP_MODE = "aws"
$env:BEDROCK_MODEL_ID = $BedrockModelId
$env:DATABASE_URL = $DatabaseUrl
$env:SEED_SQLITE_ON_START = "true"

$projectRootFullPath = Join-Path (Get-Location) $AgentCoreProjectRoot
$projectPath = Join-Path $projectRootFullPath $AgentCoreProjectName
$projectConfigPath = Join-Path $projectPath "agentcore\agentcore.json"
$starterConfigPath = Join-Path (Get-Location) ".bedrock_agentcore.yaml"

if ($FreshProject -and (Test-Path $projectPath)) {
    Write-Host "Moving existing AgentCore project wrapper aside for a fresh wrapper..."
    Move-DirectoryAsideFast -Path $projectPath
}

if (-not (Test-Path $projectConfigPath)) {
    Write-Host "Creating AgentCore CLI project wrapper..."
    & $AgentCoreCli create `
        --project-name $AgentCoreProjectName `
        --no-agent `
        --output-dir $AgentCoreProjectRoot `
        --skip-git `
        --skip-python-setup `
        --skip-install `
        --json
    if ($LASTEXITCODE -ne 0) {
        throw "AgentCore project creation failed."
    }
}

if (-not (Test-Path $starterConfigPath)) {
    throw "Missing .bedrock_agentcore.yaml. Run the old starter toolkit configure once or recreate the AgentCore config before importing."
}

Write-Host "Importing starter-toolkit AgentCore config into current CLI project..."
Push-Location $projectPath
try {
    & $AgentCoreCli import --source $starterConfigPath -y
    if ($LASTEXITCODE -ne 0) {
        throw "AgentCore import failed."
    }
}
finally {
    Pop-Location
}

if ($ExecutionRoleArn) {
    Write-Host "Applying execution role override to AgentCore project config..."
    $projectConfig = Get-Content -Raw -LiteralPath $projectConfigPath | ConvertFrom-Json
    $runtime = $projectConfig.runtimes | Where-Object { $_.name -eq $AgentName } | Select-Object -First 1
    if (-not $runtime) {
        throw "Could not find runtime '$AgentName' in $projectConfigPath"
    }
    $runtime.executionRoleArn = $ExecutionRoleArn
    $projectConfigJson = $projectConfig | ConvertTo-Json -Depth 20
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($projectConfigPath, $projectConfigJson, $utf8NoBom)
}

$runtimePackagePath = Join-Path (Join-Path $projectPath "app") $AgentName
if ((Test-Path $runtimePackagePath) -and ($runtimePackagePath.StartsWith($projectPath))) {
    Write-Host "Refreshing AgentCore runtime package..."
    Move-DirectoryAsideFast -Path $runtimePackagePath
}
New-Item -ItemType Directory -Force -Path $runtimePackagePath | Out-Null
Copy-Item -LiteralPath (Join-Path (Get-Location) "Dockerfile.agentcore") -Destination (Join-Path $runtimePackagePath "Dockerfile") -Force
Copy-Item -LiteralPath (Join-Path (Get-Location) "requirements-agentcore.txt") -Destination (Join-Path $runtimePackagePath "requirements-agentcore.txt") -Force
Copy-Item -LiteralPath (Join-Path (Get-Location) "app") -Destination (Join-Path $runtimePackagePath "app") -Recurse -Force
Copy-Item -LiteralPath (Join-Path (Get-Location) "database") -Destination (Join-Path $runtimePackagePath "database") -Recurse -Force

$cdkPath = Join-Path $projectPath "agentcore\cdk"
$cdkNodeModulesPath = Join-Path $cdkPath "node_modules"
if (-not (Test-Path $cdkNodeModulesPath)) {
    Write-Host "Installing AgentCore CDK dependencies..."
    if (-not (Test-Path (Join-Path $cdkPath "package.json"))) {
        throw "AgentCore CDK package.json not found at: $cdkPath"
    }
    $npmCli = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if (-not $npmCli) { $npmCli = Get-Command npm -ErrorAction SilentlyContinue }
    if (-not $npmCli) { throw "npm was not found. Install Node.js and rerun this script." }

    & $npmCli.Source --prefix $cdkPath install
    $npmInstallExitCode = $LASTEXITCODE
    if ($npmInstallExitCode -ne 0) {
        throw "Could not install AgentCore CDK dependencies."
    }
}

Write-Host "Launching AgentCore runtime..."
Push-Location $projectPath
try {
    & $AgentCoreCli deploy --target default --yes --verbose
    $deployExitCode = $LASTEXITCODE
}
finally {
    Pop-Location
}
if ($deployExitCode -ne 0) {
    Write-Host ""
    Write-Host "AgentCore deploy command failed. Check the deploy log printed below for the root error."
    $diagnoseScript = Join-Path $PSScriptRoot "diagnose_agentcore_launch.ps1"
    if (Test-Path $diagnoseScript) {
        Write-Host ""
        Write-Host "Collecting AgentCore launch diagnostics..."
        & $diagnoseScript -AwsRegion $AwsRegion -AgentName $AgentName -AgentCoreProjectName $AgentCoreProjectName -AgentCoreProjectRoot $AgentCoreProjectRoot
    }
    throw "AgentCore launch failed."
}

Write-Host "AgentCore status:"
Push-Location $projectPath
try {
    $statusOutput = & $AgentCoreCli status --json 2>&1
}
finally {
    Pop-Location
}
Write-Host $statusOutput

$runtimeArn = ($statusOutput | Select-String -Pattern 'arn:aws:[^\s"'']*agentcore[^\s"'']*' -AllMatches).Matches.Value | Select-Object -First 1

Write-Host ""
if ($runtimeArn) {
    Write-Host "Detected Agent Runtime ARN:"
    Write-Host $runtimeArn
}
else {
    Write-Host "Could not auto-detect the Agent Runtime ARN. Copy it from the status output above."
}
Write-Host ""
Write-Host "Redeploy Lightsail with:"
Write-Host '$env:APP_MODE="aws"'
if ($runtimeArn) {
    Write-Host "`$env:AGENT_RUNTIME_ARN=`"$runtimeArn`""
}
else {
    Write-Host '$env:AGENT_RUNTIME_ARN="arn:aws:bedrock-agentcore:..."'
}
Write-Host 'powershell.exe -ExecutionPolicy Bypass -File .\scripts\deploy_lightsail_single_container.ps1'

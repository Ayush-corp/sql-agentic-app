param(
    [string]$AwsRegion = $env:AWS_REGION,
    [string]$AwsAccountId = $env:AWS_ACCOUNT_ID,
    [string]$ServiceName = $env:SERVICE_NAME,
    [string]$ContainerLabel = $env:CONTAINER_LABEL,
    [string]$ContainerPower = $env:CONTAINER_POWER,
    [string]$ContainerScale = $env:CONTAINER_SCALE,
    [string]$ImageName = $env:IMAGE_NAME,
    [string]$AppMode = $env:APP_MODE,
    [string]$AppEnv = $env:APP_ENV,
    [string]$DatabaseUrl = $env:DATABASE_URL,
    [string]$AgentRuntimeArn = $env:AGENT_RUNTIME_ARN,
    [string]$BedrockModelId = $env:BEDROCK_MODEL_ID,
    [string]$AwsAccessKeyId = $env:AWS_ACCESS_KEY_ID,
    [string]$AwsSecretAccessKey = $env:AWS_SECRET_ACCESS_KEY,
    [string]$AwsSessionToken = $env:AWS_SESSION_TOKEN
)

if (-not $AwsRegion) { $AwsRegion = "ap-south-1" }
if (-not $AwsAccountId) { $AwsAccountId = "116934094160" }
if (-not $ServiceName) { $ServiceName = "sql-agentic-app" }
if (-not $ContainerLabel) { $ContainerLabel = "sql-agentic-app" }
if (-not $ContainerPower) { $ContainerPower = "nano" }
if (-not $ContainerScale) { $ContainerScale = "1" }
if (-not $ImageName) { $ImageName = "sql-agentic-app-single" }
if (-not $AppMode) { $AppMode = "local" }
if (-not $AppEnv) { $AppEnv = "production" }
if (-not $DatabaseUrl) { $DatabaseUrl = "sqlite:////app/data/demo.db" }
if (-not $BedrockModelId) { $BedrockModelId = "amazon.nova-micro-v1:0" }

$lightsailCtlPath = "C:\Temp\lightsailctl"
if ((Test-Path (Join-Path $lightsailCtlPath "lightsailctl.exe")) -and ($env:PATH -notlike "*$lightsailCtlPath*")) {
    $env:PATH = "$lightsailCtlPath;$env:PATH"
}

Write-Host "Preflight: checking AWS CLI..."
aws sts get-caller-identity --query Account --output text
if ($LASTEXITCODE -ne 0) { throw "AWS CLI is not authenticated. Run aws configure first." }

Write-Host "Preflight: checking lightsailctl..."
$lightsailCtlCommand = Get-Command lightsailctl -ErrorAction SilentlyContinue
if (-not $lightsailCtlCommand) {
    throw "lightsailctl plugin was not found. Install it to C:\Temp\lightsailctl\lightsailctl.exe or add it to PATH."
}
$lightsailCtlCheck = & $lightsailCtlCommand.Source --version 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "lightsailctl check failed:"
    Write-Host $lightsailCtlCheck
    throw "lightsailctl is present but cannot run. Reinstall the Windows AMD64 plugin and run: Unblock-File C:\Temp\lightsailctl\lightsailctl.exe"
}

Write-Host "Preflight: checking Docker..."
docker version --format "{{.Server.Version}}"
if ($LASTEXITCODE -ne 0) { throw "Docker is not running or Docker CLI is unavailable." }

Write-Host "Deployment settings:"
Write-Host "  region: $AwsRegion"
Write-Host "  account: $AwsAccountId"
Write-Host "  service: $ServiceName"
Write-Host "  power: $ContainerPower"
Write-Host "  scale: $ContainerScale"
Write-Host "  mode: $AppMode"
Write-Host "  database: $DatabaseUrl"
if ($AppMode -eq "aws" -and $AgentRuntimeArn) {
    Write-Host "  model path: AgentCore"
} elseif ($AppMode -eq "aws") {
    Write-Host "  model path: Bedrock direct from same container"
}

Write-Host "Building single-container image..."
docker buildx build --load --progress=plain -f Dockerfile.single -t "${ImageName}:latest" .
if ($LASTEXITCODE -ne 0) {
    Write-Host "docker buildx --load failed; trying docker build fallback..."
    docker build --progress=plain -f Dockerfile.single -t "${ImageName}:latest" .
}
if ($LASTEXITCODE -ne 0) { throw "Docker build failed." }

docker image inspect "${ImageName}:latest" *> $null
if ($LASTEXITCODE -ne 0) {
    throw "Docker image '${ImageName}:latest' was not loaded into the local Docker image store."
}

Write-Host "Ensuring Lightsail container service exists..."
aws lightsail get-container-services --service-name $ServiceName --region $AwsRegion *> $null
if ($LASTEXITCODE -ne 0) {
    $createOutput = aws lightsail create-container-service `
        --service-name $ServiceName `
        --power $ContainerPower `
        --scale $ContainerScale `
        --region $AwsRegion 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host "AWS error while creating Lightsail container service:"
        Write-Host $createOutput
        throw "Could not create Lightsail container service."
    }
}

Write-Host "Waiting for Lightsail service to be ready..."
for ($i = 1; $i -le 40; $i++) {
    $state = aws lightsail get-container-services `
        --service-name $ServiceName `
        --region $AwsRegion `
        --query "containerServices[0].state" `
        --output text
    Write-Host "  service state: $state"
    if ($state -eq "READY" -or $state -eq "RUNNING") {
        break
    }
    Start-Sleep -Seconds 15
}

Write-Host "Pushing image to Lightsail..."
$pushOutput = aws lightsail push-container-image `
    --service-name $ServiceName `
    --label $ContainerLabel `
    --image "${ImageName}:latest" `
    --region $AwsRegion 2>&1
if ($LASTEXITCODE -ne 0) { throw "Could not push image to Lightsail." }

$escapedServiceName = [regex]::Escape($ServiceName)
$escapedContainerLabel = [regex]::Escape($ContainerLabel)
$imageRefPattern = ":$escapedServiceName\.$escapedContainerLabel\.\d+"
$imageRef = ($pushOutput | Select-String -Pattern $imageRefPattern -AllMatches).Matches.Value | Select-Object -Last 1
if (-not $imageRef) {
    Write-Host "Could not parse image reference from push output. Raw push output:"
    Write-Host $pushOutput
    Write-Host "Trying to read latest image reference from Lightsail..."
    $imagesJson = aws lightsail get-container-images `
        --service-name $ServiceName `
        --region $AwsRegion `
        --output json
    if ($LASTEXITCODE -eq 0 -and $imagesJson) {
        $imageRef = (($imagesJson | ConvertFrom-Json).containerImages |
            Where-Object { $_.image -match $imageRefPattern } |
            Sort-Object createdAt |
            Select-Object -Last 1).image
    }
    if (-not $imageRef) {
        throw "Could not parse or discover the Lightsail image reference."
    }
}

Write-Host "Using Lightsail image: $imageRef"

$environment = @{
    APP_ENV = $AppEnv
    APP_MODE = $AppMode
    AWS_REGION = $AwsRegion
    DATABASE_URL = $DatabaseUrl
    BACKEND_URL = "http://127.0.0.1:8000"
    PUBLIC_BACKEND_LABEL = "Public via /backend, internal FastAPI on the same container"
    BACKEND_ROOT_PATH = "/backend"
    SEED_SQLITE_ON_START = "true"
    AGENT_RUNTIME_ARN = "$AgentRuntimeArn"
    BEDROCK_MODEL_ID = $BedrockModelId
}

if ($AppMode -eq "aws") {
    if (-not $AwsAccessKeyId -or -not $AwsSecretAccessKey) {
        Write-Host "WARNING: APP_MODE=aws is set but AWS_ACCESS_KEY_ID/AWS_SECRET_ACCESS_KEY are not set in this shell."
        Write-Host "         Bedrock direct calls inside Lightsail will fail unless credentials are provided another way."
    }
    if ($AwsAccessKeyId) { $environment.AWS_ACCESS_KEY_ID = $AwsAccessKeyId }
    if ($AwsSecretAccessKey) { $environment.AWS_SECRET_ACCESS_KEY = $AwsSecretAccessKey }
    if ($AwsSessionToken) { $environment.AWS_SESSION_TOKEN = $AwsSessionToken }
}

$containers = @{
    $ContainerLabel = @{
        image = $imageRef
        ports = @{ "8501" = "HTTP" }
        environment = $environment
    }
} | ConvertTo-Json -Depth 6 -Compress

$publicEndpoint = @{
    containerName = $ContainerLabel
    containerPort = 8501
    healthCheck = @{
        path = "/"
        successCodes = "200-399"
    }
} | ConvertTo-Json -Depth 6 -Compress

$containersFile = Join-Path $env:TEMP "sql-agentic-app-lightsail-containers.json"
$publicEndpointFile = Join-Path $env:TEMP "sql-agentic-app-lightsail-public-endpoint.json"
Set-Content -LiteralPath $containersFile -Value $containers -Encoding ascii
Set-Content -LiteralPath $publicEndpointFile -Value $publicEndpoint -Encoding ascii

Write-Host "Deploying one public container..."
$deploymentOutput = aws lightsail create-container-service-deployment `
    --service-name $ServiceName `
    --region $AwsRegion `
    --containers "file://$containersFile" `
    --public-endpoint "file://$publicEndpointFile" 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "AWS error while creating Lightsail deployment:"
    Write-Host $deploymentOutput
    throw "Could not create Lightsail deployment."
}

Write-Host "Waiting for deployment to become active..."
for ($i = 1; $i -le 40; $i++) {
    $deploymentState = aws lightsail get-container-services `
        --service-name $ServiceName `
        --region $AwsRegion `
        --query "containerServices[0].currentDeployment.state" `
        --output text
    Write-Host "  deployment state: $deploymentState"
    if ($deploymentState -eq "ACTIVE") {
        break
    }
    Start-Sleep -Seconds 15
}

$url = aws lightsail get-container-services `
    --service-name $ServiceName `
    --region $AwsRegion `
    --query "containerServices[0].url" `
    --output text

Write-Host "frontend/backend single-container URL: $url"
Write-Host "mode: $AppMode"
Write-Host "sqlite: $DatabaseUrl"

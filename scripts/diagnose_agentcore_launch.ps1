param(
    [string]$AwsRegion = $env:AWS_REGION,
    [string]$AgentName = $env:AGENTCORE_AGENT_NAME,
    [string]$AgentCoreProjectName = $env:AGENTCORE_PROJECT_NAME,
    [string]$AgentCoreProjectRoot = $env:AGENTCORE_PROJECT_ROOT
)

if (-not $AwsRegion) { $AwsRegion = "ap-south-1" }
if (-not $AgentName) { $AgentName = "sql_analyst_agent" }
if (-not $AgentCoreProjectName) { $AgentCoreProjectName = "sqlanalystagent" }
if (-not $AgentCoreProjectRoot) { $AgentCoreProjectRoot = ".agentcore_project" }

$env:AGENTCORE_SUPPRESS_RECOMMENDATION = "1"
$agentcoreCommand = Get-Command agentcore.cmd -ErrorAction SilentlyContinue
if (-not $agentcoreCommand) { $agentcoreCommand = Get-Command agentcore -ErrorAction SilentlyContinue }
$AgentCoreCli = if ($agentcoreCommand) { $agentcoreCommand.Source } else { $null }
$projectPath = Join-Path (Join-Path (Get-Location) $AgentCoreProjectRoot) $AgentCoreProjectName

Write-Host "AgentCore diagnostics"
Write-Host "  region: $AwsRegion"
Write-Host "  agent: $AgentName"
Write-Host "  project path: $projectPath"
Write-Host ""

if ($AgentCoreCli -and (Test-Path $projectPath)) {
    Write-Host "AgentCore status:"
    Push-Location $projectPath
    try {
        $statusOutput = & $AgentCoreCli status --json 2>&1
        $statusOutput | ForEach-Object { Write-Host $_ }
    }
    finally {
        Pop-Location
    }
    Write-Host ""
}
elseif (-not $AgentCoreCli) {
    Write-Host "AgentCore CLI not found."
}
else {
    Write-Host "AgentCore project not found yet."
}

$localLogRoot = Join-Path $projectPath "agentcore\.cli\logs"
if (Test-Path $localLogRoot) {
    Write-Host ""
    Write-Host "Latest local AgentCore CLI logs:"
    Get-ChildItem -Recurse -File -LiteralPath $localLogRoot |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 3 |
        ForEach-Object {
            Write-Host ""
            Write-Host $_.FullName
            Get-Content -Tail 100 -LiteralPath $_.FullName
        }
    Write-Host ""
}

$projectNamesJson = aws codebuild list-projects --region $AwsRegion --output json 2>$null
if ($LASTEXITCODE -ne 0 -or -not $projectNamesJson) {
    Write-Host "Could not list CodeBuild projects. Check codebuild:ListProjects permission."
    exit 0
}

$projectNames = ($projectNamesJson | ConvertFrom-Json).projects |
    Where-Object { $_ -like "*$AgentName*" -or $_ -like "*AgentCore*" -or $_ -like "*agentcore*" }

if (-not $projectNames) {
    Write-Host "No matching CodeBuild project found for agent '$AgentName'."
    Write-Host "This usually means AgentCore deploy failed before the CodeBuild stage."
    Write-Host "Do not create this CodeBuild project manually; AgentCore/CDK must create it after CDK bootstrap succeeds."
    exit 0
}

Write-Host "Matching CodeBuild projects:"
$projectNames | ForEach-Object { Write-Host "  $_" }
Write-Host ""

foreach ($projectName in $projectNames) {
    $buildIdsJson = aws codebuild list-builds-for-project `
        --project-name $projectName `
        --region $AwsRegion `
        --sort-order DESCENDING `
        --output json 2>$null

    if ($LASTEXITCODE -ne 0 -or -not $buildIdsJson) {
        Write-Host "Could not list builds for project '$projectName'."
        continue
    }

    $buildId = (($buildIdsJson | ConvertFrom-Json).ids | Select-Object -First 1)
    if (-not $buildId) {
        Write-Host "No builds found for project '$projectName'."
        continue
    }

    $buildJson = aws codebuild batch-get-builds `
        --ids $buildId `
        --region $AwsRegion `
        --output json

    if ($LASTEXITCODE -ne 0 -or -not $buildJson) {
        Write-Host "Could not read build '$buildId'."
        continue
    }

    $build = ($buildJson | ConvertFrom-Json).builds[0]
    Write-Host "Latest build:"
    Write-Host "  id: $($build.id)"
    Write-Host "  status: $($build.buildStatus)"
    Write-Host "  current phase: $($build.currentPhase)"
    Write-Host ""

    Write-Host "Build phases:"
    foreach ($phase in $build.phases) {
        $contexts = @()
        foreach ($context in $phase.contexts) {
            if ($context.message) { $contexts += $context.message }
        }
        $contextText = if ($contexts) { " - " + ($contexts -join " | ") } else { "" }
        Write-Host "  $($phase.phaseType): $($phase.phaseStatus)$contextText"
    }
    Write-Host ""

    if ($build.logs.deepLink) {
        Write-Host "CloudWatch log link:"
        Write-Host $build.logs.deepLink
        Write-Host ""
    }

    if ($build.logs.groupName -and $build.logs.streamName) {
        Write-Host "Last CodeBuild log events:"
        aws logs get-log-events `
            --log-group-name $build.logs.groupName `
            --log-stream-name $build.logs.streamName `
            --region $AwsRegion `
            --limit 80 `
            --query "events[].message" `
            --output text
        Write-Host ""
    }
}

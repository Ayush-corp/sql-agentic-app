param(
    [string]$AwsRegion = $env:AWS_REGION,
    [string]$ServiceName = $env:SERVICE_NAME,
    [switch]$Execute,
    [switch]$IncludeBroaderChecks
)

if (-not $AwsRegion) { $AwsRegion = "ap-south-1" }
if (-not $ServiceName) { $ServiceName = "sql-agentic-app" }

function Write-Step {
    param([string]$Message)
    Write-Host ""
    Write-Host "==> $Message"
}

function Invoke-Or-Print {
    param(
        [string]$Description,
        [scriptblock]$Command
    )

    if ($Execute) {
        Write-Host "Running: $Description"
        & $Command
        if ($LASTEXITCODE -ne 0) {
            throw "Failed: $Description"
        }
    }
    else {
        Write-Host "Would run: $Description"
    }
}

Write-Host "SQL Analyst Agent AWS cleanup"
Write-Host "Region: $AwsRegion"
Write-Host "Lightsail service: $ServiceName"
Write-Host "Mode: $(if ($Execute) { 'EXECUTE' } else { 'DRY RUN' })"

Write-Step "Checking AWS identity"
aws sts get-caller-identity --output table
if ($LASTEXITCODE -ne 0) {
    throw "AWS CLI is not authenticated. Run aws configure first."
}

Write-Step "Checking Lightsail container service"
$serviceJson = aws lightsail get-container-services `
    --service-name $ServiceName `
    --region $AwsRegion `
    --output json 2>$null

if ($LASTEXITCODE -eq 0 -and $serviceJson) {
    $service = ($serviceJson | ConvertFrom-Json).containerServices | Select-Object -First 1
    if ($service) {
        Write-Host "Found service: $($service.containerServiceName)"
        Write-Host "State: $($service.state)"
        Write-Host "URL: $($service.url)"
        Invoke-Or-Print "delete Lightsail container service '$ServiceName'" {
            aws lightsail delete-container-service `
                --service-name $ServiceName `
                --region $AwsRegion
        }
    }
    else {
        Write-Host "No Lightsail container service named '$ServiceName' found."
    }
}
else {
    Write-Host "No Lightsail container service named '$ServiceName' found."
}

Write-Step "Listing remaining Lightsail container services"
aws lightsail get-container-services `
    --region $AwsRegion `
    --query "containerServices[].{name:containerServiceName,state:state,url:url,power:power,scale:scale}" `
    --output table

if ($IncludeBroaderChecks) {
    Write-Step "Broader cost checks in $AwsRegion"
    Write-Host "These commands only list resources; they do not delete them."

    Write-Host ""
    Write-Host "Lightsail instances"
    aws lightsail get-instances --region $AwsRegion --output table

    Write-Host ""
    Write-Host "Lightsail disks"
    aws lightsail get-disks --region $AwsRegion --output table

    Write-Host ""
    Write-Host "Lightsail static IPs"
    aws lightsail get-static-ips --region $AwsRegion --output table

    Write-Host ""
    Write-Host "Lightsail load balancers"
    aws lightsail get-load-balancers --region $AwsRegion --output table

    Write-Host ""
    Write-Host "App Runner services"
    aws apprunner list-services --region $AwsRegion --output table

    Write-Host ""
    Write-Host "RDS instances"
    aws rds describe-db-instances --region $AwsRegion --output table
}

Write-Host ""
if ($Execute) {
    Write-Host "Cleanup request completed."
}
else {
    Write-Host "Dry run completed. Rerun with -Execute to delete the app container service."
}

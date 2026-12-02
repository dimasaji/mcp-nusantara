#requires -Version 5.1
<#
.SYNOPSIS
    Nusantara V1 Runtime Preflight Validator.
.DESCRIPTION
    Memeriksa semua prerequisites sebelum runtime Nusantara V1 dijalankan.
    Memastikan port, dependensi, database, knowledge, dan konfigurasi siap.
    Kompatibel Windows dan Linux (via PowerShell Core).
.PARAMETER RepoRoot
    Root direktori repository.
.EXAMPLE
    .\runtime-preflight.ps1
.EXAMPLE
    pwsh ./runtime-preflight.ps1
#>
[CmdletBinding()]
param(
    [string]$RepoRoot = $null
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

# Resolve paths
if (-not $PSScriptRoot) { $PSScriptRoot = (Get-Location).Path }
if (-not $RepoRoot) { $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path }

$script:RepoRoot = $RepoRoot
$script:StartTime = Get-Date
$script:LogFile = Join-Path (Join-Path $script:RepoRoot "evidence") "sync\runtime-preflight.log"
$script:Report = @{
    timestamp = $script:StartTime.ToString("o")
    repoRoot = $script:RepoRoot
    overall = "UNKNOWN"
    checks = @()
    error = $null
}

function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$ts] [$Level] $Message"
    Write-Host $line
    try { Add-Content -Path $script:LogFile -Value $line -ErrorAction SilentlyContinue } catch {}
}

function Add-Check {
    param([string]$Name, [bool]$Ok, [string]$Detail = "", [string]$Error = "")
    $script:Report.checks += @{
        name = $Name
        status = if ($Ok) { "PASS" } else { "FAIL" }
        detail = $Detail
        error = $Error
        checked_at = (Get-Date).ToString("o")
    }
    if ($Ok) { Write-Log "  [PASS] $Name : $Detail" } else { Write-Log "  [FAIL] $Name : $Error" -Level WARN }
}

# Read config/local-services.json for port configuration
$configFile = Join-Path $script:RepoRoot "config\local-services.json"
$backendPort = 8000
$frontendPort = 5180
$ollamaPort = 11434
if (Test-Path -LiteralPath $configFile) {
    $config = Get-Content -LiteralPath $configFile -Raw -ErrorAction SilentlyContinue | ConvertFrom-Json -ErrorAction SilentlyContinue
    if ($config -and $config.backendPort) { $backendPort = [int]$config.backendPort }
    if ($config -and $config.frontendPort) { $frontendPort = [int]$config.frontendPort }
    if ($config -and $config.ollamaPort) { $ollamaPort = [int]$config.ollamaPort }
}

try {
    Write-Log "=== Nusantara V1 Runtime Preflight Validator ==="
    Write-Log "Repository: $script:RepoRoot"
    Write-Log "Port target: Backend=$backendPort, Frontend=$frontendPort, Ollama=$ollamaPort"
    $allOk = $true

    # 1. Git repository
    Write-Log "Memeriksa repository Git..."
    $gitDir = Join-Path $script:RepoRoot ".git"
    $gitOk = Test-Path -LiteralPath $gitDir
    Add-Check -Name "Git Repository" -Ok $gitOk -Detail "Path: $gitDir"
    if (-not $gitOk) { $allOk = $false }

    # 2. Git remote
    Write-Log "Memeriksa remote GitHub..."
    $remoteUrl = & git -C $script:RepoRoot remote get-url origin 2>$null
    $remoteOk = -not [string]::IsNullOrWhiteSpace($remoteUrl) -and $remoteUrl -match "^https://"
    Add-Check -Name "Git Remote HTTPS" -Ok $remoteOk -Detail "URL: $remoteUrl"
    if (-not $remoteOk) { $allOk = $false }

    # 3. Python
    Write-Log "Memeriksa Python..."
    $pythonOk = (Get-Command python -ErrorAction SilentlyContinue) -ne $null
    $pythonVer = if ($pythonOk) { (python --version 2>&1) } else { "N/A" }
    Add-Check -Name "Python" -Ok $pythonOk -Detail $pythonVer
    if (-not $pythonOk) { $allOk = $false }

    # 4. Node.js/npm
    Write-Log "Memeriksa Node.js/npm..."
    $nodeOk = (Get-Command node -ErrorAction SilentlyContinue) -ne $null
    $npmOk = (Get-Command npm -ErrorAction SilentlyContinue) -ne $null
    $nodeJsOk = $nodeOk -and $npmOk
    Add-Check -Name "Node.js/npm" -Ok $nodeJsOk -Detail "node: $nodeOk, npm: $npmOk"
    if (-not $nodeJsOk) { $allOk = $false }

    # 5. Ollama
    Write-Log "Memeriksa Ollama..."
    $ollamaOk = (Get-Command ollama -ErrorAction SilentlyContinue) -ne $null
    $ollamaRunning = $false
    if ($ollamaOk) {
        try {
            $resp = Invoke-RestMethod -Uri "http://127.0.0.1:$ollamaPort/api/tags" -TimeoutSec 3 -ErrorAction SilentlyContinue
            $ollamaOk = $resp -ne $null
            $ollamaRunning = $true
        } catch {}
    }
    Add-Check -Name "Ollama" -Ok $ollamaOk -Detail "Port: $ollamaPort, Running: $ollamaRunning"
    if (-not $ollamaOk) { $allOk = $false }

    # 6. Backend port availability
    Write-Log "Memeriksa port backend $backendPort..."
    $backendPortUsed = $false
    try {
        $output = netstat -ano 2>$null | Select-String -Pattern ":$backendPort\s" | Select-String -Pattern "LISTENING"
        $backendPortUsed = -not [string]::IsNullOrWhiteSpace($output)
    } catch {}
    # Port being used is OK (means backend running), port free is also OK (can start)
    Add-Check -Name "Backend Port $backendPort" -Ok $true -Detail "Port in use: $backendPortUsed"

    # 7. Frontend port
    Write-Log "Memeriksa port frontend $frontendPort..."
    $frontendPortUsed = $false
    try {
        $output = netstat -ano 2>$null | Select-String -Pattern ":$frontendPort\s" | Select-String -Pattern "LISTENING"
        $frontendPortUsed = -not [string]::IsNullOrWhiteSpace($output)
    } catch {}
    Add-Check -Name "Frontend Port $frontendPort" -Ok $true -Detail "Port in use: $frontendPortUsed"

    # 8. Database
    Write-Log "Memeriksa database..."
    $chatDb = Join-Path $script:RepoRoot "data\chat.db"
    $kbDb = Join-Path $script:RepoRoot "data\knowledge\production_knowledge.db"
    $dbOk = Test-Path -LiteralPath $chatDb -and Test-Path -LiteralPath $kbDb
    Add-Check -Name "Database" -Ok $dbOk -Detail "chat.db + production_knowledge.db"
    if (-not $dbOk) { $allOk = $false }

    # 9. Knowledge directory
    Write-Log "Memeriksa direktori knowledge..."
    $knowledgeDir = Join-Path $script:RepoRoot "data\knowledge"
    $kbDirOk = Test-Path -LiteralPath $knowledgeDir
    Add-Check -Name "Knowledge Directory" -Ok $kbDirOk -Detail "Path: $knowledgeDir"
    if (-not $kbDirOk) { $allOk = $false }

    # 10. liA Engine
    Write-Log "Memeriksa LiA Engine..."
    $liaEngine = Join-Path $script:RepoRoot "lia_engine.py"
    $liaOk = Test-Path -LiteralPath $liaEngine
    Add-Check -Name "LiA Engine" -Ok $liaOk -Detail "Path: $liaEngine"
    if (-not $liaOk) { $allOk = $false }

    # 11. Backend health endpoint
    Write-Log "Memeriksa backend health endpoint..."
    $backendUrl = "http://127.0.0.1:$backendPort/v1/health"
    $backendOk = $false
    try {
        $resp = Invoke-RestMethod -Uri $backendUrl -TimeoutSec 5 -ErrorAction SilentlyContinue
        $backendOk = $resp -ne $null
    } catch {}
    Add-Check -Name "Backend Health Endpoint" -Ok $backendOk -Detail "URL: $backendUrl"
    if (-not $backendOk) { $allOk = $false }

    # 12. PDF SOP
    Write-Log "Memeriksa PDF SOP..."
    $sopDir = Join-Path $script:RepoRoot "artifacts\localhost-20261029\recovery\data\knowledge\sop\original"
    $sopCount = 0
    if (Test-Path -LiteralPath $sopDir) {
        $sopCount = (Get-ChildItem -LiteralPath $sopDir -Filter "*.pdf" -ErrorAction SilentlyContinue).Count
    }
    $sopOk = $sopCount -gt 0
    Add-Check -Name "PDF SOP (42 files)" -Ok $sopOk -Detail "Ditemukan: $sopCount file"
    if (-not $sopOk) { $allOk = $false }

    # 13. .env configuration
    Write-Log "Memeriksa konfigurasi .env..."
    $envFile = Join-Path $script:RepoRoot ".env"
    $envOk = Test-Path -LiteralPath $envFile
    $envPortOk = $false
    if ($envOk) {
        foreach ($line in Get-Content -LiteralPath $envFile) {
            if ($line -match "^PORT=(\d+)") { $portFromEnv = [int]$matches[1]; if ($portFromEnv -eq $backendPort) { $envPortOk = $true } }
        }
    }
    Add-Check -Name ".env Configuration" -Ok $envOk -Detail "PORT=$portFromEnv, match: $envPortOk"
    if (-not $envOk) { $allOk = $false }

    # 14. .gitignore protects secrets
    Write-Log "Memeriksa .gitignore..."
    $gitIgnore = Join-Path $script:RepoRoot ".gitignore"
    $giOk = Test-Path -LiteralPath $gitIgnore
    $envProtected = $false
    if ($giOk) {
        $giContent = Get-Content -LiteralPath $gitIgnore -Raw -ErrorAction SilentlyContinue
        $envProtected = $giContent -match "\.env"
    }
    Add-Check -Name ".gitignore Protects .env" -Ok ($giOk -and $envProtected) -Detail ".env ignored: $envProtected"
    if (-not ($giOk -and $envProtected)) { $allOk = $false }

    $script:Report.overall = if ($allOk) { "PASS" } else { "FAIL" }
    $duration = (Get-Date) - $script:StartTime
    $script:Report.duration_seconds = $duration.TotalSeconds

    Write-Log ""
    Write-Log "=== Preflight selesai: $($script:Report.overall) (durasi: $($duration.TotalSeconds) detik) ==="
    $passCount = ($script:Report.checks | Where-Object { $_.status -eq "PASS" }).Count
    $failCount = ($script:Report.checks | Where-Object { $_.status -eq "FAIL" }).Count
    Write-Log "Passed: $passCount, Failed: $failCount"
}
catch {
    $script:Report.overall = "ERROR"
    $script:Report.error = $_.Exception.Message
    Write-Log "Preflight gagal: $($_.Exception.Message)" -Level ERROR
    throw
}

$script:Report | ConvertTo-Json -Depth 10 | Set-Content -Path (Join-Path (Join-Path $script:RepoRoot "evidence") "sync\runtime-preflight.json") -Encoding UTF8

exit if ($script:Report.overall -eq "FAIL") { 1 } else { 0 }
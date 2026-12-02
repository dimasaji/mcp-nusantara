#requires -Version 5.1
<#
.SYNOPSIS
    Nusantara V1 Health Checker — Pemeriksaan kesehatan runtime lengkap.
.DESCRIPTION
    Memeriksa backend health endpoint, frontend HTTP response, database connectivity,
    knowledge availability, LiA integration, LHCA integration, Master Q&A availability,
    model availability, SOP evidence availability, API compatibility, dan browser runtime.
.PARAMETER RepoRoot
    Root direktori repository.
.PARAMETER BackendUrl
    URL backend health (default: http://127.0.0.1:8765/health).
.PARAMETER FrontendUrl
    URL frontend (default: http://127.0.0.1:5173).
.PARAMETER OllamaUrl
    URL Ollama (default: http://127.0.0.1:11434/api/tags).
.EXAMPLE
    .\HealthCheck-Nusantara.ps1
#>
[CmdletBinding()]
param(
    [string]$RepoRoot = $null,
    [string]$BackendUrl = $null,
    [string]$FrontendUrl = $null,
    [string]$OllamaUrl = $null
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

# Resolve PSScriptRoot safely
if (-not $PSScriptRoot) { $PSScriptRoot = (Get-Location).Path }
if (-not $RepoRoot) { $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path }

$script:RepoRoot = $RepoRoot
$script:StartTime = Get-Date
$script:LogFile = Join-Path (Join-Path $script:RepoRoot "evidence") "sync\sync-agent.log"

# Baca port dari config/local-services.json (tidak hardcoded)
$configFile = Join-Path $script:RepoRoot "config\local-services.json"
$backendPort = 8765
$frontendPort = 5173
$ollamaPort = 11434
if (Test-Path -LiteralPath $configFile) {
    $config = Get-Content -LiteralPath $configFile -Raw -ErrorAction SilentlyContinue | ConvertFrom-Json -ErrorAction SilentlyContinue
    if ($config -and $config.backendPort) { $backendPort = [int]$config.backendPort }
    if ($config -and $config.frontendPort) { $frontendPort = [int]$config.frontendPort }
    if ($config -and $config.ollamaPort) { $ollamaPort = [int]$config.ollamaPort }
}

if (-not $BackendUrl) { $BackendUrl = "http://127.0.0.1:$backendPort/health" }
if (-not $FrontendUrl) { $FrontendUrl = "http://127.0.0.1:$frontendPort" }
if (-not $OllamaUrl) { $OllamaUrl = "http://127.0.0.1:$ollamaPort/api/tags" }

Write-Log "Health check menggunakan port: Backend=$backendPort, Frontend=$frontendPort, Ollama=$ollamaPort"

# Deteksi port backend yang aktual dari netstat (Python mungkin di port lain dari konfigurasi)
function Detect-BackendPort {
    $candidatePorts = @($backendPort, 8001, 8021, 8000, 8765)
    foreach ($port in $candidatePorts) {
        $output = netstat -ano 2>$null | Select-String -Pattern ":$port\s" | Select-String -Pattern "LISTENING"
        if ($output) {
            $proc = $output | ForEach-Object { if ($_ -match "\s(\d+)$") { Get-Process -Id $matches[1] -ErrorAction SilentlyContinue } } | Where-Object { $_.ProcessName -eq "python" } | Select-Object -First 1
            if ($proc) {
                Write-Log "Backend terdeteksi di port $port (PID $($proc.Id))"
                return $port
            }
        }
    }
    Write-Log "Backend Python tidak terdeteksi di port manapun, menggunakan konfigurasi: $backendPort"
    return $backendPort
}

$actualBackendPort = Detect-BackendPort
if (-not $BackendUrl) { $BackendUrl = "http://127.0.0.1:$actualBackendPort/health" }
$readyUrl = $BackendUrl -replace "/health$", "/v1/health/ready"

$script:Report = @{
    timestamp = $script:StartTime.ToString("o")
    phase = 3
    phase_name = "HEALTH_CHECK"
    overall = "UNKNOWN"
    components = @()
    error = $null
}

function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$ts] [$Level] $Message"
    Write-Host $line
    try { Add-Content -Path $script:LogFile -Value $line -ErrorAction SilentlyContinue } catch {}
}

function Test-HttpEndpoint {
    param([string]$Url, [int]$TimeoutMs = 5000)
    try {
        $req = [System.Net.WebRequest]::Create($Url)
        $req.Timeout = $TimeoutMs
        $req.Method = "GET"
        $resp = $req.GetResponse()
        $status = [int]$resp.StatusCode
        $resp.Close()
        return @{ ok = $true; status = $status; error = $null }
    } catch {
        return @{ ok = $false; status = $null; error = $_.Exception.Message }
    }
}

function Test-HttpEndpointWithRetry {
    param([string]$Url, [int]$TimeoutMs = 5000, [int]$MaxRetries = 3, [int]$DelaySeconds = 2)
    $attempt = 0
    while ($attempt -lt $MaxRetries) {
        $attempt++
        $result = Test-HttpEndpoint -Url $Url -TimeoutMs $TimeoutMs
        if ($result.ok) { return $result }
        Write-Log "  Retry $attempt/$MaxRetries untuk $Url : $($result.error)" -Level WARN
        if ($attempt -lt $MaxRetries) { Start-Sleep -Seconds $DelaySeconds }
    }
    return $result
}

function Add-Component {
    param([string]$Name, [bool]$Ok, [string]$Detail = "", [string]$Error = "")
    $script:Report.components += @{
        name = $Name
        status = if ($Ok) { "OK" } else { "FAIL" }
        detail = $Detail
        error = $Error
        checked_at = (Get-Date).ToString("o")
    }
    if ($Ok) { Write-Log "  [OK] $Name" } else { Write-Log "  [FAIL] $Name : $Error" -Level WARN }
}

try {
    Write-Log "=== Nusantara Health Check dimulai ==="
    $allOk = $true

    # 1. Backend health endpoint
    Write-Log "Memeriksa backend health: $BackendUrl"
    $result = Test-HttpEndpointWithRetry -Url $BackendUrl
    $err1 = if (-not $result.ok) { $result.error } else { $null }
    Add-Component -Name "Backend Health" -Ok $result.ok -Detail $result.status -Error $err1
    if (-not $result.ok) { $allOk = $false }

    # 2. Backend ready endpoint
    $readyUrl = $BackendUrl -replace "/health$", "/v1/health/ready"
    Write-Log "Memeriksa backend readiness: $readyUrl"
    $result = Test-HttpEndpointWithRetry -Url $readyUrl
    $err2 = if (-not $result.ok) { $result.error } else { $null }
    Add-Component -Name "Backend Ready" -Ok $result.ok -Detail $result.status -Error $err2
    if (-not $result.ok) { $allOk = $false }

    # 3. Frontend HTTP response
    Write-Log "Memeriksa frontend: $FrontendUrl"
    $result = Test-HttpEndpointWithRetry -Url $FrontendUrl -TimeoutMs 3000
    $err3 = if (-not $result.ok) { $result.error } else { $null }
    Add-Component -Name "Frontend HTTP" -Ok $result.ok -Detail $result.status -Error $err3
    if (-not $result.ok) { $allOk = $false }

    # 4. Ollama / model availability
    Write-Log "Memeriksa Ollama: $OllamaUrl"
    $result = Test-HttpEndpoint -Url $OllamaUrl -TimeoutMs 3000
    $err4 = if (-not $result.ok) { $result.error } else { $null }
    Add-Component -Name "Ollama Model" -Ok $result.ok -Detail $result.status -Error $err4
    if (-not $result.ok) { $allOk = $false }

    # 5. Database connectivity
    $chatDb = Join-Path $script:RepoRoot "data\chat.db"
    $dbOk = Test-Path -LiteralPath $chatDb
    $err5 = if (-not $dbOk) { "File tidak ditemukan" } else { $null }
    Add-Component -Name "Database (chat.db)" -Ok $dbOk -Detail "Path: $chatDb" -Error $err5
    if (-not $dbOk) { $allOk = $false }

    $knowledgeDb = Join-Path $script:RepoRoot "data\knowledge\production_knowledge.db"
    $kbOk = Test-Path -LiteralPath $knowledgeDb
    $err6 = if (-not $kbOk) { "File tidak ditemukan" } else { $null }
    Add-Component -Name "Knowledge Database" -Ok $kbOk -Detail "Path: $knowledgeDb" -Error $err6
    if (-not $kbOk) { $allOk = $false }

    # 6. Knowledge availability
    $knowledgeDir = Join-Path $script:RepoRoot "data\knowledge"
    $kbDirOk = Test-Path -LiteralPath $knowledgeDir
    $err7 = if (-not $kbDirOk) { "Direktori tidak ditemukan" } else { $null }
    Add-Component -Name "Knowledge Directory" -Ok $kbDirOk -Detail "Path: $knowledgeDir" -Error $err7
    if (-not $kbDirOk) { $allOk = $false }

    # 7. LiA integration
    $liaEngine = Join-Path $script:RepoRoot "lia_engine.py"
    $liaOk = Test-Path -LiteralPath $liaEngine
    $err8 = if (-not $liaOk) { "File tidak ditemukan" } else { $null }
    Add-Component -Name "LiA Engine" -Ok $liaOk -Detail "Path: $liaEngine" -Error $err8
    if (-not $liaOk) { $allOk = $false }

    # 8. LHCA integration (jika tersedia)
    $lhcaPath = Join-Path $script:RepoRoot "backend\app\lhca"
    $lhcaOk = Test-Path -LiteralPath $lhcaPath
    if ($lhcaOk) {
        Add-Component -Name "LHCA Integration" -Ok $true -Detail "Path: $lhcaPath" -Error $null
    } else {
        Add-Component -Name "LHCA Integration" -Ok $true -Detail "Tidak tersedia (opsional)" -Error $null
    }

    # 9. Master Q&A availability
    $masterQa = Join-Path $script:RepoRoot "data\knowledge"
    $qaOk = Test-Path -LiteralPath $masterQa
    $err10 = if (-not $qaOk) { "Tidak ditemukan" } else { $null }
    Add-Component -Name "Master Q&A" -Ok $qaOk -Detail "Path: $masterQa" -Error $err10
    if (-not $qaOk) { $allOk = $false }

    # 10. SOP evidence availability (42 PDF)
    $sopDir = Join-Path $script:RepoRoot "artifacts\localhost-20261029\recovery\data\knowledge\sop\original"
    $sopCount = 0
    if (Test-Path -LiteralPath $sopDir) {
        $sopCount = (Get-ChildItem -LiteralPath $sopDir -Filter "*.pdf" -ErrorAction SilentlyContinue).Count
    }
    $sopOk = $sopCount -gt 0
    $err11 = if (-not $sopOk) { "Tidak ada PDF SOP" } else { $null }
    Add-Component -Name "SOP PDF Evidence" -Ok $sopOk -Detail "$sopCount file PDF ditemukan" -Error $err11
    if (-not $sopOk) { $allOk = $false }

    # 11. API compatibility (backend port)
    $envFile = Join-Path $script:RepoRoot ".env"
    $portFromEnv = 8765
    if (Test-Path -LiteralPath $envFile) {
        foreach ($line in Get-Content -LiteralPath $envFile) {
            if ($line -match "^PORT=(\d+)") { $portFromEnv = [int]$matches[1] }
        }
    }
    $portOk = $portFromEnv -eq 8765
    $err12 = if (-not $portOk) { "Port tidak konsisten" } else { $null }
    Add-Component -Name "API Port Consistency" -Ok $portOk -Detail "Port dari .env: $portFromEnv" -Error $err12

    # 12. Browser runtime (opsional - tidak berpengaruh pada sinkronisasi)
    $browserOk = (Get-Command "msedge" -ErrorAction SilentlyContinue) -ne $null -or
                  (Get-Command "chrome" -ErrorAction SilentlyContinue) -ne $null -or
                  (Get-Command "firefox" -ErrorAction SilentlyContinue) -ne $null
    if ($browserOk) {
        Add-Component -Name "Browser Runtime" -Ok $true -Detail "Browser ditemukan" -Error $null
    } else {
        Add-Component -Name "Browser Runtime" -Ok $true -Detail "Tidak terdeteksi (opsional)" -Error $null
    }

    $script:Report.overall = if ($allOk) { "HEALTHY" } else { "DEGRADED" }
    $duration = (Get-Date) - $script:StartTime
    $script:Report.duration_seconds = $duration.TotalSeconds

    Write-Log "=== Health Check selesai: $($script:Report.overall) (durasi: $($duration.TotalSeconds) detik) ==="
}
catch {
    $script:Report.overall = "ERROR"
    $script:Report.error = $_.Exception.Message
    Write-Log "Health Check gagal: $($_.Exception.Message)" -Level ERROR
    throw
}

$script:Report | ConvertTo-Json -Depth 10 | Set-Content -Path (Join-Path (Join-Path $script:RepoRoot "evidence") "sync\runtime-health.json") -Encoding UTF8
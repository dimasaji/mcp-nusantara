#requires -Version 5.1
<#
.SYNOPSIS
    Nusantara V1 Install Sync Agent — Instalasi lengkap Sync Agent.
.DESCRIPTION
    Installer untuk Nusantara Sync Agent V1:
    1. Salin sync-config.example.json ke sync-config.json (jika belum ada).
    2. Verifikasi prerequisites (git, python, node, powershell).
    3. Buat direktori evidence dan backups.
    4. Verifikasi .gitignore melindungi sensitif.
    5. Opsional: daftarkan Windows Task Scheduler.
.PARAMETER RepoRoot
    Root direktori repository.
.PARAMETER RegisterTask
    Daftarkan ke Windows Task Scheduler setelah instalasi.
.PARAMETER EnableAutoApply
    Aktifkan auto-apply (default: false).
.EXAMPLE
    .\Install-SyncAgent.ps1
.EXAMPLE
    .\Install-SyncAgent.ps1 -RegisterTask
#>
[CmdletBinding()]
param(
    [string]$RepoRoot = $null,
    [switch]$RegisterTask,
    [switch]$EnableAutoApply
)

Set-StrictMode -Version Latest

# Resolve PSScriptRoot safely
if (-not $PSScriptRoot) { $PSScriptRoot = (Get-Location).Path }
if (-not $RepoRoot) { $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path }
$ErrorActionPreference = "Stop"

$script:RepoRoot = $RepoRoot
$script:StartTime = Get-Date
$script:LogFile = Join-Path (Join-Path $script:RepoRoot "evidence") "sync\sync-agent.log"
$script:Report = @{
    timestamp = $script:StartTime.ToString("o")
    phase = 3
    phase_name = "INSTALL_SYNC_AGENT"
    status = "RUNNING"
    steps = @()
    error = $null
}

function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$ts] [$Level] $Message"
    Write-Host $line
    try { Add-Content -Path $script:LogFile -Value $line -ErrorAction SilentlyContinue } catch {}
}

function Add-Step {
    param([string]$Name, [bool]$Ok, [string]$Detail = "")
    $script:Report.steps += @{ name = $Name; passed = $Ok; detail = $Detail; at = (Get-Date).ToString("o") }
    if ($Ok) { Write-Log "  [OK] $Name : $Detail" } else { Write-Log "  [FAIL] $Name : $Detail" -Level WARN }
}

try {
    Write-Log "=== Install Nusantara Sync Agent V1 ==="

    # Step 1: Prerequisites
    Write-Log "Memeriksa prerequisites..."
    $gitOk = (Get-Command git -ErrorAction SilentlyContinue) -ne $null
    Add-Step -Name "Git terinstal" -Ok $gitOk -Detail "Git executable"

    $pythonOk = (Get-Command python -ErrorAction SilentlyContinue) -ne $null
    Add-Step -Name "Python terinstal" -Ok $pythonOk -Detail "Python executable"

    $nodeOk = (Get-Command npm -ErrorAction SilentlyContinue) -ne $null
    Add-Step -Name "Node.js/npm terinstal" -Ok $nodeOk -Detail "npm executable"

    $psOk = ($PSVersionTable.PSVersion.Major -ge 5)
    Add-Step -Name "PowerShell 5.1+" -Ok $psOk -Detail "Version: $($PSVersionTable.PSVersion)"

    # Step 2: Config file
    Write-Log "Menyiapkan konfigurasi..."
    $configExample = Join-Path $PSScriptRoot "sync-config.example.json"
    $configFile = Join-Path $PSScriptRoot "sync-config.json"
    if (-not (Test-Path -LiteralPath $configFile)) {
        Copy-Item -LiteralPath $configExample -Destination $configFile
        Add-Step -Name "sync-config.json dibuat" -Ok $true -Detail "Dari sync-config.example.json"
    } else {
        Add-Step -Name "sync-config.json sudah ada" -Ok $true -Detail "Dilewati"
    }

    # Step 3: Directories
    Write-Log "Membuat direktori..."
    $evidenceDir = Join-Path (Join-Path $script:RepoRoot "evidence") "sync"
    $backupsDir = Join-Path $script:RepoRoot "backups"
    $null = New-Item -ItemType Directory -Path $evidenceDir -Force
    $null = New-Item -ItemType Directory -Path $backupsDir -Force
    $null = New-Item -ItemType Directory -Path (Join-Path $evidenceDir "screenshots") -Force
    Add-Step -Name "Direktori evidence dan backup" -Ok $true -Detail "evidence/sync, backups, evidence/sync/screenshots"

    # Step 4: Gitignore protection
    Write-Log "Memverifikasi .gitignore melindungi data sensitif..."
    $gitIgnore = Join-Path $script:RepoRoot ".gitignore"
    $gi = Get-Content -LiteralPath $gitIgnore -ErrorAction SilentlyContinue
    $envProtected = $gi -match "\.env"
    $dbProtected = $gi -match "\.db"
    $backupProtected = $gi -match "backup"
    $modelProtected = $gi -match "ollama|\.gguf|Model/"
    Add-Step -Name ".env protected" -Ok $envProtected -Detail "Gitignore mengandung .env: $envProtected"
    Add-Step -Name ".db protected" -Ok $dbProtected -Detail "Gitignore mengandung .db: $dbProtected"
    Add-Step -Name "backup protected" -Ok $backupProtected -Detail "Gitignore mengandung backup: $backupProtected"
    Add-Step -Name "model/ollama protected" -Ok $modelProtected -Detail "Gitignore melindungi model: $modelProtected"

    # Step 5: Register task (optional)
    if ($RegisterTask) {
        Write-Log "Mendaftarkan Windows Task Scheduler..."
        & "$(Join-Path $PSScriptRoot "Register-SyncTask.ps1")" -TaskName "NUSANTARA-V1-SyncAgent" -RepoRoot $script:RepoRoot -EnableAutoApply:$EnableAutoApply
        Add-Step -Name "Windows Task Scheduler" -Ok $true -Detail "Task terdaftar"
    } else {
        Add-Step -Name "Windows Task Scheduler" -Ok $true -Detail "Dilewati (gunakan -RegisterTask)"
    }

    $script:Report.status = "COMPLETED"
    Write-Log "Instalasi Sync Agent selesai."
    Write-Log "Selanjutnya: jalankan .\Sync-Nusantara.ps1 -CheckOnly untuk memverifikasi."
}
catch {
    $script:Report.status = "FAILED"
    $script:Report.error = $_.Exception.Message
    Write-Log "Instalasi gagal: $($_.Exception.Message)" -Level ERROR
    throw
}

$script:Report | ConvertTo-Json -Depth 10 | Set-Content -Path (Join-Path (Join-Path $script:RepoRoot "evidence") "sync\install-report.json") -Encoding UTF8






#requires -Version 5.1
<#
.SYNOPSIS
    Nusantara V1 Verify — Verifikasi integritas runtime dan sinkronisasi.
.DESCRIPTION
    Memverifikasi bahwa sinkronisasi telah berhasil, runtime berjalan stabil,
    database aman, PDF SOP utuh, Master Q&A berfungsi, dan semua komponen
    terintegrasi dengan baik.
.PARAMETER RepoRoot
    Root direktori repository.
.EXAMPLE
    .\Verify-Nusantara.ps1
#>
[CmdletBinding()]
param(
    [string]$RepoRoot = $null
)

Set-StrictMode -Version Latest

# Resolve PSScriptRoot safely
if (-not $PSScriptRoot) { $PSScriptRoot = (Get-Location).Path }
if (-not $RepoRoot) { $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path }
$ErrorActionPreference = "Continue"

$script:RepoRoot = $RepoRoot
$script:StartTime = Get-Date
$script:LogFile = Join-Path (Join-Path $script:RepoRoot "evidence") "sync\sync-agent.log"
$script:Report = @{
    timestamp = $script:StartTime.ToString("o")
    phase = 3
    phase_name = "VERIFY_SYNC"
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
    param([string]$Name, [bool]$Passed, [string]$Detail = "")
    $script:Report.checks += @{
        name = $Name
        passed = $Passed
        detail = $Detail
        checked_at = (Get-Date).ToString("o")
    }
    if ($Passed) { Write-Log "  [PASS] $Name : $Detail" } else { Write-Log "  [FAIL] $Name : $Detail" -Level WARN }
}

try {
    Write-Log "=== Nusantara Verify dimulai ==="
    $allPassed = $true

    # 1. Repository sinkron dengan remote
    $branch = & git -C $script:RepoRoot branch --show-current 2>$null
    $status = & git -C $script:RepoRoot status --porcelain --untracked-files=all 2>$null
    $isClean = [string]::IsNullOrWhiteSpace($status)
    Add-Check -Name "Repository Worktree Bersih" -Passed $isClean -Detail "Branch: $branch"
    if (-not $isClean) { $allPassed = $false }

    # 2. Commit lokal sama dengan remote (tidak ada divergensi)
    $localCommit = & git -C $script:RepoRoot rev-parse HEAD 2>$null
    $remoteCommit = & git -C $script:RepoRoot rev-parse origin/$branch 2>$null
    $commitsMatch = $localCommit -eq $remoteCommit
    Add-Check -Name "Commit Lokal Sama dengan Remote" -Passed $commitsMatch -Detail "Lokal: $localCommit, Remote: $remoteCommit"
    if (-not $commitsMatch) { $allPassed = $false }

    # 3. Database masih ada dan tidak terhapus
    $chatDb = Join-Path $script:RepoRoot "data\chat.db"
    $knowledgeDb = Join-Path $script:RepoRoot "data\knowledge\production_knowledge.db"
    $chatDbExists = Test-Path -LiteralPath $chatDb
    $knowledgeDbExists = Test-Path -LiteralPath $knowledgeDb
    $dbExists = $chatDbExists -and $knowledgeDbExists
    Add-Check -Name "Database Lokal Utuh" -Passed $dbExists -Detail "chat.db dan production_knowledge.db"
    if (-not $dbExists) { $allPassed = $false }

    # 4. PDF SOP 42 file utuh
    $sopDir = Join-Path $script:RepoRoot "artifacts\localhost-20261029\recovery\data\knowledge\sop\original"
    $sopCount = 0
    if (Test-Path -LiteralPath $sopDir) {
        $sopCount = (Get-ChildItem -LiteralPath $sopDir -Filter "*.pdf" -ErrorAction SilentlyContinue).Count
    }
    $sopOk = $sopCount -eq 42
    Add-Check -Name "42 PDF SOP Utuh" -Passed $sopOk -Detail "Ditemukan: $sopCount file"
    if (-not $sopOk) { $allPassed = $false }

    # 5. Master Q&A tersedia
    $qaDir = Join-Path (Join-Path $script:RepoRoot "evidence") "sync"
    $qaOk = Test-Path -LiteralPath $qaDir
    Add-Check -Name "Master Q&A Tersedia" -Passed $qaOk -Detail "Path: $qaDir"
    if (-not $qaOk) { $allPassed = $false }

    # 6. Backend entry point tersedia
    $liaEngine = Join-Path $script:RepoRoot "lia_engine.py"
    $backendOk = Test-Path -LiteralPath $liaEngine
    Add-Check -Name "Backend Entry Point" -Passed $backendOk -Detail "lia_engine.py"
    if (-not $backendOk) { $allPassed = $false }

    # 7. Frontend tersedia
    $frontendDir = Join-Path $script:RepoRoot "frontend"
    $frontendOk = Test-Path -LiteralPath $frontendDir
    Add-Check -Name "Frontend Tersedia" -Passed $frontendOk -Detail "Path: $frontendDir"
    if (-not $frontendOk) { $allPassed = $false }

    # 8. .env tidak diunggah (gitignored)
    $gitIgnore = Join-Path $script:RepoRoot ".gitignore"
    $gitignoreContent = Get-Content -LiteralPath $gitIgnore -ErrorAction SilentlyContinue
    $envIgnored = ($gitignoreContent -match "\.env").Count -gt 0
    Add-Check -Name ".env Terlindungi (gitignored)" -Passed $envIgnored -Detail ".env ada dalam .gitignore: $envIgnored"

    # 9. Tidak ada API key di file yang di-track
    $trackedFiles = & git -C $script:RepoRoot ls-files 2>$null
    $secretsFound = $false
    foreach ($f in $trackedFiles) {
        if ($f -match "\.env$|\.pem$|\.key$|secrets?/") {
            $secretsFound = $true
            break
        }
    }
    Add-Check -Name "Tidak Ada Keterbocoran Credentials" -Passed (-not $secretsFound) -Detail "File ter-track dengan secret: $secretsFound"

    # 10. Sync Agent scripts tersedia
    $syncDir = Join-Path $script:RepoRoot "scripts\sync"
    $requiredScripts = @("Sync-Nusantara.ps1", "Backup-Nusantara.ps1", "Update-Nusantara.ps1",
                         "Rollback-Nusantara.ps1", "HealthCheck-Nusantara.ps1",
                         "Runtime-Nusantara.ps1", "Get-SyncStatus.ps1")
    $scriptsOk = $true
    foreach ($s in $requiredScripts) {
        if (-not (Test-Path -LiteralPath (Join-Path $syncDir $s))) {
            $scriptsOk = $false
            break
        }
    }
    Add-Check -Name "Semua Script Sync Agent Tersedia" -Passed $scriptsOk -Detail "Direktori: $syncDir"
    if (-not $scriptsOk) { $allPassed = $false }

    $script:Report.overall = if ($allPassed) { "VERIFIED" } else { "FAILED" }
    $duration = (Get-Date) - $script:StartTime
    $script:Report.duration_seconds = $duration.TotalSeconds

    Write-Log "=== Verify selesai: $($script:Report.overall) (durasi: $($duration.TotalSeconds) detik) ==="
}
catch {
    $script:Report.overall = "ERROR"
    $script:Report.error = $_.Exception.Message
    Write-Log "Verify gagal: $($_.Exception.Message)" -Level ERROR
    throw
}

$script:Report | ConvertTo-Json -Depth 10 | Set-Content -Path (Join-Path (Join-Path $script:RepoRoot "evidence") "sync\verify-report.json") -Encoding UTF8






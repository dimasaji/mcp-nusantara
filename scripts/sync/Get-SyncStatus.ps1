#requires -Version 5.1
<#
.SYNOPSIS
    Nusantara V1 Get Sync Status — Lihat status sinkronisasi terkini.
.DESCRIPTION
    Menampilkan status sinkronisasi terakhir, kondisi repository, health runtime,
    dan laporan terbaru dari evidence/sync/.
.PARAMETER RepoRoot
    Root direktori repository.
.EXAMPLE
    .\Get-SyncStatus.ps1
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
$evidenceDir = Join-Path (Join-Path $script:RepoRoot "evidence") "sync"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  NUSANTARA V1 SYNC AGENT STATUS" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Repository status
Write-Host "--- Repository ---" -ForegroundColor Yellow
$branch = & git -C $script:RepoRoot branch --show-current 2>$null
$commit = & git -C $script:RepoRoot rev-parse HEAD 2>$null
$status = & git -C $script:RepoRoot status --porcelain --untracked-files=all 2>$null
$isDirty = -not [string]::IsNullOrWhiteSpace($status)
Write-Host "Branch       : $branch"
Write-Host "Commit       : $commit"
Write-Host "Worktree     : $(if ($isDirty) { "KOTOR" } else { "BERSIH" })"
Write-Host ""

# Sync report
$syncReport = Join-Path $evidenceDir "sync-report.json"
if (Test-Path -LiteralPath $syncReport) {
    Write-Host "--- Sync Report Terakhir ---" -ForegroundColor Yellow
    $report = Get-Content -LiteralPath $syncReport -Raw -ErrorAction SilentlyContinue | ConvertFrom-Json -ErrorAction SilentlyContinue
    if ($report) {
        Write-Host "Timestamp    : $($report.timestamp)"
        Write-Host "Mode         : $($report.mode)"
        Write-Host "Status       : $($report.status)"
        Write-Host "Commit before: $($report.commit_before)"
        Write-Host "Commit after : $($report.commit_after)"
        Write-Host "Error        : $($report.error)"
    }
    Write-Host ""
}

# Health report
$healthReport = Join-Path $evidenceDir "runtime-health.json"
if (Test-Path -LiteralPath $healthReport) {
    Write-Host "--- Runtime Health ---" -ForegroundColor Yellow
    $health = Get-Content -LiteralPath $healthReport -Raw -ErrorAction SilentlyContinue | ConvertFrom-Json -ErrorAction SilentlyContinue
    if ($health) {
        Write-Host "Overall      : $($health.overall)"
        foreach ($c in $health.components) {
            Write-Host "  $($c.name) : $($c.status)"
        }
    }
    Write-Host ""
}

# Scheduled task
Write-Host "--- Windows Task Scheduler ---" -ForegroundColor Yellow
$taskName = "NUSANTARA-V1-SyncAgent"
$task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
if ($task) {
    Write-Host "Task         : $taskName (TERDAFTAR)"
    Write-Host "State        : $($task.State)"
} else {
    Write-Host "Task         : $taskName (BELUM TERDAFTAR)"
}
Write-Host ""

# Backup
$backupManifest = Join-Path $evidenceDir "backup-manifest.json"
if (Test-Path -LiteralPath $backupManifest) {
    Write-Host "--- Backup Terakhir ---" -ForegroundColor Yellow
    $backup = Get-Content -LiteralPath $backupManifest -Raw -ErrorAction SilentlyContinue | ConvertFrom-Json -ErrorAction SilentlyContinue
    if ($backup) {
        Write-Host "Timestamp    : $($backup.timestamp)"
        Write-Host "Files        : $($backup.files.Count)"
        Write-Host "Dir          : $($backup.backup_dir)"
    }
    Write-Host ""
}

Write-Host "========================================" -ForegroundColor Cyan






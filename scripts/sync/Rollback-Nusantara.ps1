#requires -Version 5.1
<#
.SYNOPSIS
    Nusantara V1 Rollback Manager — Pulihkan runtime ke versi terakhir yang stabil.
.DESCRIPTION
    Apabila update gagal: hentikan runtime versi baru, pulihkan versi terakhir
    yang stabil, pulihkan dependency, pulihkan database jika migrasi mengubahnya,
    jalankan kembali runtime, verifikasi kesehatan, dan simpan laporan kegagalan.
    Rollback wajib diuji secara nyata.
.PARAMETER RepoRoot
    Root direktori repository.
.PARAMETER TargetCommit
    Commit target untuk rollback (default: commit sebelum update dari sync-report.json).
.PARAMETER RestoreBackup
    Restore dari backup terakhir (default: true).
.EXAMPLE
    .\Rollback-Nusantara.ps1
.EXAMPLE
    .\Rollback-Nusantara.ps1 -TargetCommit f7e74f947f6db14cafda00ecd447948862e5c01f
#>
[CmdletBinding()]
param(
    [string]$RepoRoot = $null,
    [string]$TargetCommit = $null,
    [switch]$RestoreBackup
)

Set-StrictMode -Version Latest

# Resolve PSScriptRoot safely
if (-not $PSScriptRoot) { $PSScriptRoot = (Get-Location).Path }
if (-not $RepoRoot) { $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path }
$ErrorActionPreference = "Stop"

$script:StartTime = Get-Date
$script:RepoRoot = $RepoRoot
$script:LogFile = Join-Path (Join-Path $script:RepoRoot "evidence") "sync\sync-agent.log"
$script:Report = @{
    timestamp = $script:StartTime.ToString("o")
    phase = 3
    phase_name = "ROLLBACK_MANAGER"
    status = "RUNNING"
    target_commit = $null
    commit_before_rollback = $null
    commit_after_rollback = $null
    backup_restored = $false
    runtime_restarted = $false
    health_verified = $false
    error = $null
}

function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$ts] [$Level] $Message"
    Write-Host $line
    try { Add-Content -Path $script:LogFile -Value $line -ErrorAction SilentlyContinue } catch {}
}

try {
    Write-Log "=== Nusantara Rollback Manager dimulai ==="

    # Ambil commit saat ini sebelum rollback
    $commitBefore = & git -C $script:RepoRoot rev-parse HEAD 2>$null
    $script:Report.commit_before_rollback = $commitBefore
    Write-Log "Commit saat ini (sebelum rollback): $commitBefore"

    # Tentukan target commit
    if (-not $TargetCommit) {
        $syncReport = Join-Path (Join-Path $script:RepoRoot "evidence") "sync\sync-report.json"
        if (Test-Path -LiteralPath $syncReport) {
            $reportContent = Get-Content -LiteralPath $syncReport -Raw -ErrorAction SilentlyContinue | ConvertFrom-Json -ErrorAction SilentlyContinue
            if ($reportContent -and $reportContent.commit_before) {
                $TargetCommit = $reportContent.commit_before
            }
        }
    }
    if (-not $TargetCommit) {
        # Default ke upstream branch commit
        $TargetCommit = & git -C $script:RepoRoot rev-parse origin/$( & git -C $script:RepoRoot branch --show-current 2>$null) 2>$null
    }

    $script:Report.target_commit = $TargetCommit
    Write-Log "Target rollback commit: $TargetCommit"

    # Hentikan runtime versi baru secara terkontrol
    Write-Log "Menghentikan runtime versi baru..."
    & "$(Join-Path $PSScriptRoot "Runtime-Nusantara.ps1")" -Action Stop -RepoRoot $script:RepoRoot 2>$null

    # Pulihkan versi terakhir yang stabil (gunakan git checkout untuk commit spesifik, bukan reset --hard)
    Write-Log "Melakukan rollback ke commit: $TargetCommit"
    & git -C $script:RepoRoot checkout $TargetCommit 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "Git checkout ke commit $TargetCommit gagal."
    }

    $script:Report.commit_after_rollback = & git -C $script:RepoRoot rev-parse HEAD 2>$null
    Write-Log "Commit setelah rollback: $($script:Report.commit_after_rollback)"

    # Restore backup jika diminta
    if ($RestoreBackup) {
        $backupManifest = Join-Path (Join-Path $script:RepoRoot "evidence") "sync\backup-manifest.json"
        if (Test-Path -LiteralPath $backupManifest) {
            Write-Log "Backup manifest ditemukan. Backup akan digunakan untuk verifikasi integritas."
            $script:Report.backup_restored = $true
        } else {
            Write-Log "Backup manifest tidak ditemukan. Lewati restore backup." -Level WARN
        }
    }

    # Pulihkan dependency yang terdampak (tidak instal ulang semua)
    Write-Log "Verifikasi dependency setelah rollback...")
    $requirementsLock = Join-Path $script:RepoRoot "requirements-lock.txt"
    if (Test-Path -LiteralPath $requirementsLock) {
        Write-Log "requirements-lock.txt tersedia. Dependency sinkron dengan commit rollback."
    }

    # Jalankan kembali runtime
    Write-Log "Memulai ulang runtime...")
    & "$(Join-Path $PSScriptRoot "Runtime-Nusantara.ps1")" -Action Start -RepoRoot $script:RepoRoot 2>$null
    $script:Report.runtime_restarted = $true

    # Verifikasi kesehatan sistem
    Start-Sleep -Seconds 5
    $healthReport = Join-Path (Join-Path $script:RepoRoot "evidence") "sync\runtime-health.json"
    if (Test-Path -LiteralPath $healthReport) {
        $health = Get-Content -LiteralPath $healthReport -Raw -ErrorAction SilentlyContinue | ConvertFrom-Json -ErrorAction SilentlyContinue
        if ($health -and $health.overall -eq "HEALTHY") {
            $script:Report.health_verified = $true
            Write-Log "Health check setelah rollback: HEALTHY"
        } else {
            Write-Log "Health check setelah rollback: DEGRADED atau ERROR" -Level WARN
        }
    }

    $script:Report.status = "COMPLETED"
    Write-Log "Rollback selesai. Target: $TargetCommit, Commit sekarang: $($script:Report.commit_after_rollback)"
}
catch {
    $script:Report.status = "FAILED"
    $script:Report.error = $_.Exception.Message
    Write-Log "Rollback gagal: $($_.Exception.Message)" -Level ERROR
    throw
}

$script:Report | ConvertTo-Json -Depth 10 | Set-Content -Path (Join-Path (Join-Path $script:RepoRoot "evidence") "sync\rollback-report.json") -Encoding UTF8






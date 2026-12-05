#requires -Version 5.1
<#
.SYNOPSIS
    Nusantara V1 Register Sync Task — Daftarkan Sync Agent ke Windows Task Scheduler.
.DESCRIPTION
    Mendaftarkan Nusantara Sync Agent ke Windows Task Scheduler dengan pengaturan:
    - Pemeriksaan ketika PC menyala dan pengguna login.
    - Pemeriksaan berkala setiap 60 menit.
    - Tidak membutuhkan koneksi langsung ke VPS.
    - Tidak menjalankan dua proses sinkronisasi bersamaan.
    - Tidak mengganggu sesi chat aktif.
    - Tidak melakukan update jika koneksi internet tidak tersedia.
    - Tidak melakukan update jika branch belum disetujui.
    - Tidak melakukan update jika terdapat konflik lokal.
.PARAMETER TaskName
    Nama task (default: NUSANTARA-V1-SyncAgent).
.PARAMETER RepoRoot
    Root direktori repository.
.PARAMETER IntervalMinutes
    Interval pemeriksaan berkala (default: 60).
.PARAMETER EnableAutoApply
    Aktifkan auto-apply (default: false, hanya setelah pengujian berhasil dan persetujuan operator).
.EXAMPLE
    .\Register-SyncTask.ps1
.EXAMPLE
    .\Register-SyncTask.ps1 -TaskName "NUSANTARA-V1-SyncAgent" -EnableAutoApply
#>
[CmdletBinding()]
param(
    [string]$TaskName = "NUSANTARA-V1-SyncAgent",
    [string]$RepoRoot = $null,
    [int]$IntervalMinutes = 60,
    [switch]$EnableAutoApply
)

Set-StrictMode -Version Latest

# Resolve PSScriptRoot safely
if (-not $PSScriptRoot) { $PSScriptRoot = (Get-Location).Path }
if (-not $RepoRoot) { $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path }
$ErrorActionPreference = "Stop"

$script:RepoRoot = $RepoRoot
$script:LogFile = Join-Path (Join-Path $script:RepoRoot "evidence") "sync\sync-agent.log"
$script:Report = @{
    timestamp = (Get-Date).ToString("o")
    phase = 4
    phase_name = "SCHEDULED_TASK_REGISTRATION"
    task_name = $TaskName
    status = "RUNNING"
    auto_apply_enabled = $EnableAutoApply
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
    Write-Log "=== Register Windows Task Scheduler: $TaskName ==="

    $syncScript = Join-Path (Join-Path $script:RepoRoot "scripts") "sync\Sync-Nusantara.ps1"
    $powershellExe = (Get-Command powershell).Source
    $arguments = "-ExecutionPolicy Bypass -File `"$syncScript`" -CheckOnly"

    if ($EnableAutoApply) {
        $arguments = "-ExecutionPolicy Bypass -File `"$syncScript`" -Apply"
        Write-Log "Auto-apply DIAKTIFKAN. Hanya aktifkan setelah pengujian berhasil dan persetujuan operator." -Level WARN
    } else {
        Write-Log "Auto-apply DINONAKTIFKAN. Hanya pemeriksaan (-CheckOnly)."
    }

    # Hapus task lama jika ada
    $existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($existing) {
        Write-Log "Task lama ditemukan. Menghapus sebelum mendaftarkan ulang..."
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    }

    # Buat trigger: saat logon + setiap 60 menit
    $triggerLogon = New-ScheduledTaskTrigger -AtLogOn
    $triggerInterval = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes $IntervalMinutes) -RepetitionDuration ([Timespan]::FromDays(365))

    # Buat action
    $action = New-ScheduledTaskAction -Execute $powershellExe -Argument $arguments -WorkingDirectory $script:RepoRoot

    # Buat settings
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -RunOnlyIfNetworkAvailable

    # Daftarkan task
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $triggerLogon, $triggerInterval -Settings $settings -Description "Nusantara V1 Sync Agent - Pemeriksaan sinkronisasi GitHub dan runtime stability"
    if ($LASTEXITCODE -ne 0) {
        throw "Register-ScheduledTask gagal dengan exit code $LASTEXITCODE. Pastikan PowerShell dijalankan sebagai Administrator."
    }

    $script:Report.status = "COMPLETED"
    Write-Log "Task terdaftar: $TaskName"
    Write-Log "Trigger 1: Saat pengguna logon"
    Write-Log "Trigger 2: Setiap $IntervalMinutes menit (ulang)"
    $autoApplyText = if ($EnableAutoApply) { "AKTIF" } else { "NONAKTIF" }
    Write-Log "Auto-apply: $autoApplyText"
    Write-Log "Action: powershell $arguments"
}
catch {
    $script:Report.status = "FAILED"
    $script:Report.error = $_.Exception.Message
    Write-Log "Pendaftaran task gagal: $($_.Exception.Message)" -Level ERROR
    throw
}

$script:Report | ConvertTo-Json -Depth 10 | Set-Content -Path (Join-Path (Join-Path $script:RepoRoot "evidence") "sync\scheduled-task-report.json") -Encoding UTF8






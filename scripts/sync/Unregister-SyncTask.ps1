#requires -Version 5.1
<#
.SYNOPSIS
    Nusantara V1 Unregister Sync Task — Hapus Sync Agent dari Windows Task Scheduler.
.DESCRIPTION
    Menghapus task Nusantara Sync Agent dari Windows Task Scheduler.
.PARAMETER TaskName
    Nama task (default: NUSANTARA-V1-SyncAgent).
.EXAMPLE
    .\Unregister-SyncTask.ps1
#>
[CmdletBinding()]
param(
    [string]$TaskName = "NUSANTARA-V1-SyncAgent"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

try {
    $existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if (-not $existing) {
        Write-Host "Task '$TaskName' tidak ditemukan. Tidak ada yang dihapus."
        exit 0
    }

    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host "Task '$TaskName' berhasil dihapus dari Windows Task Scheduler."
}
catch {
    Write-Error "Gagal menghapus task: $($_.Exception.Message)"
    exit 1
}
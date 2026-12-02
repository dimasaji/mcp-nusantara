#requires -Version 5.1
<#
.SYNOPSIS
    Nusantara V1 Backup Manager — Backup incrementally sebelum perubahan runtime.
.DESCRIPTION
    Melakukan backup source code lokal, database, konfigurasi, Master Q&A,
    knowledge index, metadata SOP, dan PDF evidence. Menggunakan checksum SHA256
    untuk validasi integritas. Backup tidak diunggah ke GitHub.
.PARAMETER RepoRoot
    Root direktori repository (default: dua level di atas folder sync).
.PARAMETER BackupRoot
    Root direktori backup (default: backups/ di root repo).
.PARAMETER UseNusantaraBackupDrive
    Manfaatkan drive NUSANTARA_BACKUP jika tersedia dan terverifikasi.
.EXAMPLE
    .\Backup-Nusantara.ps1
.EXAMPLE
    .\Backup-Nusantara.ps1 -UseNusantaraBackupDrive
#>
[CmdletBinding()]
param(
    [string]$RepoRoot = $null,
    [string]$BackupRoot = (Join-Path $PSScriptRoot "..\..\backups"),
    [switch]$UseNusantaraBackupDrive
)

Set-StrictMode -Version Latest

# Resolve PSScriptRoot safely
if (-not $PSScriptRoot) { $PSScriptRoot = (Get-Location).Path }
if (-not $RepoRoot) { $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path }
$ErrorActionPreference = "Stop"

$script:StartTime = Get-Date
$script:RepoRoot = $RepoRoot
$script:DefaultBackupRoot = $BackupRoot
$script:LogFile = Join-Path (Join-Path $script:RepoRoot "evidence") "sync\sync-agent.log"
$script:Report = @{
    timestamp = $script:StartTime.ToString("o")
    phase = 3
    phase_name = "BACKUP_MANAGER"
    status = "RUNNING"
    backup_location = $null
    files_backed_up = 0
    total_size_bytes = 0
    checksum_valid = $false
    error = $null
}

function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$ts] [$Level] $Message"
    Write-Host $line
    try { Add-Content -Path $script:LogFile -Value $line -ErrorAction SilentlyContinue } catch {}
}

function Get-Sha256 {
    param([string]$Path)
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $bytes = [System.IO.File]::ReadAllBytes($Path)
    $hash = $sha.ComputeHash($bytes)
    $sha.Dispose()
    ([BitConverter]::ToString($hash) -replace "-", "").ToLower()
}

function Test-NusantaraBackupDrive {
    $drives = Get-PSDrive -ErrorAction SilentlyContinue | Where-Object { $_.DisplayRoot -or $_.Root }
    foreach ($d in $drives) {
        if ($d.Name -eq "NUSANTARA_BACKUP" -or $d.Root -like "*NUSANTARA_BACKUP*") {
            return $true
        }
    }
    # Cek juga drive letter yang bernama NUSANTARA_BACKUP
    foreach ($letter in "C","D","E","F","G","H","I","J","K","L","M","N","O","P","Q","R","S","T","U","V","W","X","Y","Z") {
        $vol = Get-Volume -DriveLetter $letter -ErrorAction SilentlyContinue
        if ($vol -and $vol.FileSystemLabel -eq "NUSANTARA_BACKUP") {
            return $true
        }
    }
    return $false
}

try {
    # Tentukan lokasi backup
    $backupRoot = $script:DefaultBackupRoot
    if ($UseNusantaraBackupDrive -and (Test-NusantaraBackupDrive)) {
        Write-Log "Drive NUSANTARA_BACKUP tersedia. Akan digunakan untuk backup."
        $backupRoot = Join-Path (Get-PSDrive -Name "NUSANTARA_BACKUP" -ErrorAction SilentlyContinue).Root "NusantaraBackups"
    }

    $timestamp = $script:StartTime.ToString("yyyyMMdd_HHmmss")
    $backupDir = Join-Path $backupRoot "nusantara_backup_$timestamp"
    $null = New-Item -ItemType Directory -Path $backupDir -Force
    $script:Report.backup_location = $backupDir
    Write-Log "Direktori backup: $backupDir"

    # Daftar path yang perlu dibackup (incremental: hanya file yang berubah atau baru)
    $protectedPaths = @(
        "$script:RepoRoot\data",
        "$script:RepoRoot\config",
        "$script:RepoRoot\artifacts\localhost-20261029\recovery\data\knowledge\sop\original",
        "$script:RepoRoot\.env.example"
    )

    $manifest = @{
        timestamp = $script:StartTime.ToString("o")
        backup_dir = $backupDir
        source_root = $script:RepoRoot
        files = @()
    }

    $totalSize = 0
    $fileCount = 0

    foreach ($srcPath in $protectedPaths) {
        if (-not (Test-Path -LiteralPath $srcPath -ErrorAction SilentlyContinue)) {
            Write-Log "Path tidak ditemukan, dilewati: $srcPath" -Level WARN
            continue
        }

        $items = Get-ChildItem -LiteralPath $srcPath -Recurse -File -ErrorAction SilentlyContinue
        foreach ($item in $items) {
            $relPath = $item.FullName.Substring($script:RepoRoot.Length).TrimStart("\")
            $destPath = Join-Path $backupDir $relPath
            $destDir = Split-Path -Parent $destPath
            if (-not (Test-Path -LiteralPath $destDir)) {
                $null = New-Item -ItemType Directory -Path $destDir -Force
            }

            # Incremental: copy hanya jika file tujuan tidak ada atau berbeda
            $copy = $true
            if (Test-Path -LiteralPath $destPath -ErrorAction SilentlyContinue) {
                $srcHash = Get-Sha256 $item.FullName
                $dstHash = Get-Sha256 $destPath
                if ($srcHash -eq $dstHash) {
                    $copy = $false
                }
            }

            if ($copy) {
                Copy-Item -LiteralPath $item.FullName -Destination $destPath -Force
                $hash = Get-Sha256 $destPath
                $size = $item.Length
                $totalSize += $size
                $fileCount++

                $manifest.files += @{
                    path = $relPath
                    sha256 = $hash
                    size_bytes = $size
                    backed_up_at = $script:StartTime.ToString("o")
                }
            }
        }
    }

    # Simpan manifest backup dengan checksum
    $manifestPath = Join-Path $backupDir "backup-manifest.json"
    $manifest | ConvertTo-Json -Depth 10 | Set-Content -Path $manifestPath -Encoding UTF8

    # Validasi integritas backup dengan checksum ulang
    $allValid = $true
    foreach ($f in $manifest.files) {
        $fullPath = Join-Path $backupDir $f.path
        $actualHash = Get-Sha256 $fullPath
        if ($actualHash -ne $f.sha256) {
            $allValid = $false
            Write-Log "Checksum tidak cocok: $($f.path)" -Level ERROR
        }
    }

    $script:Report.status = "COMPLETED"
    $script:Report.files_backed_up = $fileCount
    $script:Report.total_size_bytes = $totalSize
    $script:Report.checksum_valid = $allValid
    Write-Log "Backup selesai. $fileCount file, $totalSize bytes. Checksum valid: $allValid"
}
catch {
    $script:Report.status = "FAILED"
    $script:Report.error = $_.Exception.Message
    Write-Log "Backup gagal: $($_.Exception.Message)" -Level ERROR
    throw
}

$manifest | ConvertTo-Json -Depth 10 | Set-Content -Path (Join-Path (Join-Path $script:RepoRoot "evidence") "sync\backup-manifest.json") -Encoding UTF8
$script:Report | ConvertTo-Json -Depth 10 | Set-Content -Path (Join-Path (Join-Path $script:RepoRoot "evidence") "sync\backup-report.json") -Encoding UTF8






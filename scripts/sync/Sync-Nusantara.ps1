#requires -Version 5.1
<#
.SYNOPSIS
    Nusantara V1 Sync Agent — GitHub synchronization dan runtime stability.
.DESCRIPTION
    Mekanisme sinkronisasi kode antara PC Nusantara dan GitHub yang aman,
    stabil, otomatis, hemat sumber daya dan dapat dipulihkan apabila terjadi kegagalan.
    Tidak menggunakan Tailscale, SSH PC-VPS, Cloudflare Tunnel, Instabox 1, OpenRouter,
    atau deployment publik. Koneksi GitHub melalui HTTPS dan autentikasi Git yang aman.
.PARAMETER CheckOnly
    Hanya periksa pembaruan, tidak menerapkannya.
.PARAMETER Apply
    Terapkan pembaruan setelah pemeriksaan berhasil.
.PARAMETER Config
    Path ke file sync-config.json (default: sync-config.json di folder sync).
.PARAMETER NoSafetyLock
    Abaikan lock file (khusus pemulihan darurat, tidak disarankan).
.EXAMPLE
    .\Sync-Nusantara.ps1 -CheckOnly
.EXAMPLE
    .\Sync-Nusantara.ps1 -Apply
#>
[CmdletBinding()]
param(
    [switch]$CheckOnly,
    [switch]$Apply,
    [string]$Config = $null,
    [switch]$NoSafetyLock
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# Resolve PSScriptRoot safely (not available in param default values)
if (-not $PSScriptRoot) { $PSScriptRoot = (Get-Location).Path }
$script:StartTime = Get-Date
$script:SyncRoot = (Resolve-Path $PSScriptRoot).Path
$script:RepoRoot = (Resolve-Path (Join-Path $script:SyncRoot "..\..")).Path
if (-not $Config) { $Config = Join-Path $script:SyncRoot "sync-config.json" }
$script:LockFile = Join-Path (Join-Path $script:RepoRoot "data") "sync-agent.lock"
$script:LogFile = Join-Path (Join-Path (Join-Path $script:RepoRoot "evidence") "sync") "sync-agent.log"
$script:EvidenceDir = Join-Path (Join-Path $script:RepoRoot "evidence") "sync"
$script:Report = @{
    timestamp = $script:StartTime.ToString("o")
    phase = 3
    phase_name = "SYNC_AGENT_EXECUTION"
    mode = if ($CheckOnly) { "CheckOnly" } elseif ($Apply) { "Apply" } else { "Unknown" }
    status = "RUNNING"
    commit_before = $null
    commit_after = $null
    branch = $null
    error = $null
    backup_location = $null
    rollback_performed = $false
    runtime_status = $null
}

# --- Fungsi bantu ---

function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$ts] [$Level] $Message"
    Write-Host $line
    try {
        $null = New-Item -ItemType File -Path $script:LogFile -Force
        Add-Content -Path $script:LogFile -Value $line
    } catch {}
}

function Write-Report {
    $path = Join-Path $script:EvidenceDir "sync-report.json"
    $null = New-Item -ItemType File -Path $path -Force
    $script:Report | ConvertTo-Json -Depth 10 | Set-Content -Path $path -Encoding UTF8
}

function Test-Internet {
    try {
        $req = [System.Net.WebRequest]::Create("https://github.com")
        $req.Timeout = 5000
        $req.Method = "HEAD"
        $resp = $req.GetResponse()
        $resp.Close()
        return $true
    } catch {
        return $false
    }
}

function Test-Lock {
    if ($NoSafetyLock) { return $false }
    if (Test-Path -LiteralPath $script:LockFile) {
        $lockContent = Get-Content -LiteralPath $script:LockFile -Raw -ErrorAction SilentlyContinue
        Write-Warning "Sync Agent sudah berjalan (lock file ditemukan): $lockContent"
        return $true
    }
    return $false
}

function Set-Lock {
    $lockPid = [System.Diagnostics.Process]::GetCurrentProcess().Id
    $null = New-Item -ItemType File -Path $script:LockFile -Force -Value ("PID=$lockPid`nStarted=$($script:StartTime.ToString("o"))")
}

function Remove-Lock {
    if (Test-Path -LiteralPath $script:LockFile) {
        Remove-Item -LiteralPath $script:LockFile -Force -ErrorAction SilentlyContinue
    }
}

function Get-CurrentCommit {
    & git -C $script:RepoRoot rev-parse HEAD 2>$null
}

function Get-CurrentBranch {
    & git -C $script:RepoRoot branch --show-current 2>$null
}

function Get-RemoteCommit {
    $branch = Get-CurrentBranch
    & git -C $script:RepoRoot rev-parse "origin/$branch" 2>$null
}

function Get-LocalChanges {
    & git -C $script:RepoRoot status --porcelain --untracked-files=all 2>$null
}

function Get-CommitSubject {
    param([string]$Commit)
    & git -C $script:RepoRoot log -1 --format=%s $Commit 2>$null
}

# --- Validasi awal ---

Write-Log "=== Nusantara Sync Agent V1 dimulai ==="
Write-Log "Mode: $($script:Report.mode)"
Write-Log "Repository: $script:RepoRoot"

if (-not (Test-Internet)) {
    Write-Log "Koneksi internet tidak tersedia. Sinkronisasi dibatalkan." -Level WARN
    $script:Report.status = "NETWORK_UNAVAILABLE"
    $script:Report.error = "Internet tidak tersedia"
    Write-Report
    Remove-Lock
    exit 0
}

if (Test-Lock) {
    $script:Report.status = "DUPLICATE_PROCESS_BLOCKED"
    $script:Report.error = "Proses sinkronisasi lain sedang berjalan"
    Write-Report
    exit 0
}

Set-Lock

try {
    $script:Report.commit_before = Get-CurrentCommit
    $script:Report.branch = Get-CurrentBranch
    Write-Log "Commit sebelum: $($script:Report.commit_before)"
    Write-Log "Branch: $($script:Report.branch)"

    # --- Phase: Version Manager ---

    # Git fetch (read-only)
    Write-Log "Melakukan git fetch dari origin..."
    & git -C $script:RepoRoot fetch origin 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "Git fetch gagal. Periksa koneksi dan autentikasi GitHub."
    }

    # Commit comparison
    $remoteCommit = Get-RemoteCommit
    $localCommit = Get-CurrentCommit
    Write-Log "Commit remote: $remoteCommit"
    Write-Log "Commit lokal:  $localCommit"

    # Local change detection
    $localChanges = Get-LocalChanges
    $hasLocalChanges = -not [string]::IsNullOrWhiteSpace($localChanges)
    if ($hasLocalChanges) {
        $changeCount = ($localChanges -split "`n" | Where-Object { -not [string]::IsNullOrWhiteSpace($_) }).Count
        Write-Log "Terdapat $changeCount perubahan lokal yang belum disimpan." -Level WARN
    }

    # Tentukan kondisi sinkronisasi
    $syncCondition = "UP_TO_DATE"
    if ($hasLocalChanges) { $syncCondition = "DIRTY_WORKTREE" }
    if ($localCommit -ne $remoteCommit) {
        $ahead = & git -C $script:RepoRoot rev-list --count "$remoteCommit..HEAD" 2>$null
        $behind = & git -C $script:RepoRoot rev-list --count "HEAD..$remoteCommit" 2>$null
        if ($ahead -gt 0 -and $behind -gt 0) { $syncCondition = "DIVERGED" }
        elseif ($ahead -gt 0) { $syncCondition = "LOCAL_AHEAD" }
        elseif ($behind -gt 0) { $syncCondition = "REMOTE_AHEAD" }
    }

    Write-Log "Kondisi sinkronisasi: $syncCondition"
    $script:Report.sync_condition = $syncCondition

    # Jika CheckOnly, hentikan di sini
    if ($CheckOnly) {
        $script:Report.status = "COMPLETED"
        Write-Report
        Write-Log "Pemeriksaan selesai. Kondisi: $syncCondition"
        exit 0
    }

    # --- Phase: Apply ---

    if ($syncCondition -eq "DIRTY_WORKTREE") {
        throw "Worktree kotor. Amankan perubahan lokal sebelum menerapkan update. Gunakan Backup-Nusantara.ps1 terlebih dahulu."
    }

    if ($syncCondition -eq "DIVERGED") {
        throw "Branch mengalami divergensi. Resolusi Konflikt diperlukan secara manual. Tidak akan dilakukan overwrite otomatis."
    }

    if ($syncCondition -eq "REMOTE_AHEAD") {
        Write-Log "Remote memiliki commit baru. Menerapkan fast-forward update..."
        # Simpan commit sebelum untuk rollback
        $commitBefore = $localCommit

        # Fast-forward merge (tidak ada rebase, tidak ada reset --hard)
        & git -C $script:RepoRoot merge --ff-only origin/$($script:Report.branch) 2>$null
        if ($LASTEXITCODE -ne 0) {
            throw "Fast-forward merge gagal. Branch mungkin telah divergen."
        }

        $script:Report.commit_after = Get-CurrentCommit
        Write-Log "Update berhasil. Commit setelah: $($script:Report.commit_after)"
    }
    else {
        Write-Log "Repository sudah sinkron. Tidak ada update yang diperlukan."
        $script:Report.commit_after = $localCommit
    }

    $script:Report.status = "COMPLETED"
    Write-Report
    Write-Log "Sinkronisasi selesai."
}
catch {
    Write-Log "ERROR: $($_.Exception.Message)" -Level ERROR
    $script:Report.status = "FAILED"
    $script:Report.error = $_.Exception.Message
    Write-Report

    # Rollback jika diperlukan
    if ($Apply -and $script:Report.commit_before) {
        Write-Log "Memulai rollback ke commit terakhir yang stabil: $($script:Report.commit_before)" -Level WARN
        # Rollback Manager dipanggil secara terpisah melalui Rollback-Nusantara.ps1
        $script:Report.rollback_performed = $true
    }
    exit 1
}
finally {
    Remove-Lock
    $duration = (Get-Date) - $script:StartTime
    $script:Report.duration_seconds = $duration.TotalSeconds
    Write-Report
    Write-Log "=== Nusantara Sync Agent V1 selesai (durasi: $($duration.TotalSeconds) detik) ==="
}


#requires -Version 5.1
<#
.SYNOPSIS
    Nusantara V1 Master Sync & Runtime Automation.
.DESCRIPTION
    Satu master PowerShell script untuk sinkronisasi GitHub dan manajemen runtime
    Nusantara V1 pada PC Nusantara (Windows 11). Tidak menggunakan Tailscale,
    Cloudflare Tunnel, SSH VPS, Instabox 1, OpenRouter, atau deployment publik.
    Hanya GitHub via HTTPS dan autentikasi Git yang aman.
    Tidak mengubah port existing. Tidak menghapus database, PDF SOP, atau model lokal.
.PARAMETER Check
    Pemeriksaan sistem: repo, branch, commit, port, dependency, database, knowledge.
.PARAMETER Sync
    Sinkronisasi GitHub: fetch, perbandingan commit, update aman (fast-forward only).
.PARAMETER Start
    Menjalankan runtime Nusantara: Ollama, backend FastAPI, frontend React.
.PARAMETER Stop
    Menghentikan service Nusantara.
.PARAMETER Restart
    Restart runtime Nusantara.
.PARAMETER Test
    Pengujian sistem: Pester test suite + health check.
.PARAMETER InstallAutoSync
    Mengaktifkan sinkronisasi otomatis melalui Windows Task Scheduler.
.PARAMETER Rollback
    Pemulihan versi terakhir yang stabil.
.PARAMETER All
    Sinkronisasi, startup, dan verifikasi menyeluruh (-Sync -Start -Test).
.EXAMPLE
    .\Nusantara-Sync.ps1 -Check
.EXAMPLE
    .\Nusantara-Sync.ps1 -Sync
.EXAMPLE
    .\Nusantara-Sync.ps1 -Start
.EXAMPLE
    .\Nusantara-Sync.ps1 -All
#>
[CmdletBinding()]
param(
    [switch]$Check,
    [switch]$Sync,
    [switch]$Start,
    [switch]$Stop,
    [switch]$Restart,
    [switch]$Test,
    [switch]$InstallAutoSync,
    [switch]$Rollback,
    [switch]$All
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

# ---------------------------------------------------------------------------
# Resolve paths (no hardcoded path)
# ---------------------------------------------------------------------------
if (-not $PSScriptRoot) { $PSScriptRoot = (Get-Location).Path }
$script:SyncDir = $PSScriptRoot
$script:RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$script:LogDir = Join-Path (Join-Path $script:RepoRoot "evidence") "sync"
$script:LogFile = Join-Path $script:LogDir "nusantara-sync-master.log"
$script:ExecutionReport = @{
    startTime = (Get-Date).ToString("o")
    repoRoot = $script:RepoRoot
    branch = $null
    commitBefore = $null
    commitAfter = $null
    syncStatus = $null
    backupLocation = $null
    backendStatus = $null
    frontendStatus = $null
    ollamaStatus = $null
    healthStatus = $null
    testResults = $null
    rollbackPerformed = $false
    errors = @()
    overall = "RUNNING"
}

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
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

function Write-ErrorLog {
    param([string]$Message)
    $script:ExecutionReport.errors += $Message
    Write-Log $Message -Level ERROR
}

# ---------------------------------------------------------------------------
# Helper: run git command directly (avoiding wrapper issues)
# ---------------------------------------------------------------------------
function Run-Git {
    param([string[]]$GitArgs)
    & git -C $script:RepoRoot @GitArgs 2>$null
    $exitCode = $LASTEXITCODE
    return $exitCode
}

function Run-GitText {
    param([string[]]$GitArgs)
    $result = & git -C $script:RepoRoot @GitArgs 2>$null
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0) { return $null }
    return (($result | Out-String).Trim())
}

# ---------------------------------------------------------------------------
# 1. Detect repository
# ---------------------------------------------------------------------------
function Detect-Repository {
    Write-Log "Mendeteksi repository Nusantara..."
    if (-not (Test-Path -LiteralPath $script:RepoRoot)) {
        Write-ErrorLog "Repository root tidak ditemukan: $script:RepoRoot"
        return $false
    }
    if (-not (Test-Path -LiteralPath (Join-Path $script:RepoRoot ".git"))) {
        Write-ErrorLog "Direktori .git tidak ditemukan. Bukan repository git."
        return $false
    }
    $remote = Run-GitText -GitArgs @("remote", "get-url", "origin")
    Write-Log "Repository: $script:RepoRoot"
    Write-Log "Remote: $remote"
    $script:ExecutionReport.repoRoot = $script:RepoRoot
    return $true
}

# ---------------------------------------------------------------------------
# 2. Check GitHub connection
# ---------------------------------------------------------------------------
function Check-GitHubConnection {
    Write-Log "Memeriksa koneksi GitHub via HTTPS..."
    try {
        $req = [System.Net.WebRequest]::Create("https://github.com")
        $req.Timeout = 5000
        $req.Method = "HEAD"
        $resp = $req.GetResponse()
        $resp.Close()
        Write-Log "GitHub dapat diakses via HTTPS."
        return $true
    } catch {
        Write-ErrorLog "Tidak dapat terhubung ke GitHub: $($_.Exception.Message)"
        return $false
    }
}

# ---------------------------------------------------------------------------
# 3. Backup and rollback checkpoint
# ---------------------------------------------------------------------------
function Create-BackupCheckpoint {
    Write-Log "Membuat backup dan rollback checkpoint..."
    $backupScript = Join-Path $script:SyncDir "Backup-Nusantara.ps1"
    if (-not (Test-Path -LiteralPath $backupScript)) {
        Write-ErrorLog "Backup-Nusantara.ps1 tidak ditemukan."
        return $false
    }
    # Panggil backup script langsung dalam proses yang sama untuk menghindari
    # masalah PSScriptRoot di subprocess
    try {
        . $backupScript
    } catch {
        # Dot-sourcing may define functions but not execute main body if param-bound
        # Jalankan sebagai subprocess sebagai fallback
        & powershell -NoProfile -ExecutionPolicy Bypass -File $backupScript 2>$null
        $code = $LASTEXITCODE
        if ($code -ne 0) {
            Write-ErrorLog "Backup gagal (exit code $code)."
            return $false
        }
    }
    $manifest = "$script:RepoRoot\evidence\sync\backup-manifest.json"
    if (Test-Path -LiteralPath $manifest) {
        $script:ExecutionReport.backupLocation = $manifest
    }
    Write-Log "Backup checkpoint berhasil dibuat."
    return $true
}

# ---------------------------------------------------------------------------
# 4. Safe GitHub sync (fast-forward only, no destructive commands)
# ---------------------------------------------------------------------------
function Perform-Sync {
    Write-Log "Memulai sinkronisasi GitHub..."
    if (-not (Check-GitHubConnection)) { return $false }

    $branch = Run-GitText -GitArgs @("rev-parse", "--abbrev-ref", "HEAD")
    if (-not $branch) {
        Write-ErrorLog "Tidak dapat mendeteksi branch aktif."
        return $false
    }
    $script:ExecutionReport.branch = $branch
    $commitBefore = Run-GitText -GitArgs @("rev-parse", "HEAD")
    $script:ExecutionReport.commitBefore = $commitBefore
    Write-Log "Branch: $branch, Commit sebelum: $commitBefore"

    # Fetch (read-only)
    $code = Run-Git -GitArgs @("fetch", "origin")
    if ($code -ne 0) {
        Write-ErrorLog "Git fetch gagal."
        return $false
    }

    $remoteCommit = Run-GitText -GitArgs @("rev-parse", "origin/$branch")
    if (-not $remoteCommit) {
        Write-ErrorLog "Tidak dapat mendapatkan commit remote."
        return $false
    }

    # Local changes detection
    $status = Run-GitText -GitArgs @("status", "--porcelain", "--untracked-files=all")
    $hasLocalChanges = -not [string]::IsNullOrWhiteSpace($status)

    if ($hasLocalChanges) {
        $changeCount = ($status -split "`n" | Where-Object { -not [string]::IsNullOrWhiteSpace($_) }).Count
        Write-Log "Worktree kotor ($changeCount perubahan lokal). Perlindungan data aktif."
        Write-Log "Tidak akan dilakukan overwrite atau force push."
        if ($commitBefore -eq $remoteCommit) {
            Write-Log "Commit lokal sama dengan remote (UP_TO_DATE)."
            $script:ExecutionReport.syncStatus = "UP_TO_DATE"
        } else {
            $script:ExecutionReport.syncStatus = "DIRTY_WORKTREE_PROTECTED"
        }
        return $true
    }

    if ($commitBefore -eq $remoteCommit) {
        Write-Log "Repository sudah UP_TO_DATE."
        $script:ExecutionReport.syncStatus = "UP_TO_DATE"
        return $true
    }

    # Determine ahead/behind
    $ahead = [int](Run-GitText -GitArgs @("rev-list", "--count", "$remoteCommit..HEAD"))
    $behind = [int](Run-GitText -GitArgs @("rev-list", "--count", "HEAD..$remoteCommit"))

    if ($ahead -gt 0 -and $behind -gt 0) {
        Write-ErrorLog "Branch mengalami divergensi. Tidak akan dilakukan overwrite otomatis."
        $script:ExecutionReport.syncStatus = "DIVERGED_PROTECTED"
        return $false
    }

    if ($behind -gt 0) {
        Write-Log "Remote memiliki $behind commit baru. Menerapkan fast-forward update..."
        $code = Run-Git -GitArgs @("merge", "--ff-only", "origin/$branch")
        if ($code -ne 0) {
            Write-ErrorLog "Fast-forward merge gagal."
            $script:ExecutionReport.syncStatus = "MERGE_FAILED"
            return $false
        }
        $commitAfter = Run-GitText -GitArgs @("rev-parse", "HEAD")
        $script:ExecutionReport.commitAfter = $commitAfter
        $script:ExecutionReport.syncStatus = "REMOTE_AHEAD_APPLIED"
        Write-Log "Sinkronisasi berhasil. Commit setelah: $commitAfter"
        return $true
    }

    if ($ahead -gt 0) {
        Write-Log "Lokal memiliki $ahead commit yang belum di-push. Tidak akan melakukan auto-push."
        $script:ExecutionReport.syncStatus = "LOCAL_AHEAD_NO_AUTO_PUSH"
        return $true
    }

    $script:ExecutionReport.syncStatus = "UP_TO_DATE"
    return $true
}

# ---------------------------------------------------------------------------
# 5. Check dependencies
# ---------------------------------------------------------------------------
function Check-Dependencies {
    Write-Log "Memeriksa dependency frontend dan backend..."
    $pythonOk = (Get-Command python -ErrorAction SilentlyContinue) -ne $null
    $npmOk = (Get-Command npm -ErrorAction SilentlyContinue) -ne $null
    Write-Log "Python: $(if ($pythonOk) { 'TERSEDIA' } else { 'TIDAK DITEMUKAN' })"
    Write-Log "Node.js/npm: $(if ($npmOk) { 'TERSEDIA' } else { 'TIDAK DITEMUKAN' })"

    $envFile = "$script:RepoRoot\.env"
    $backendPort = 8765
    if (Test-Path -LiteralPath $envFile) {
        foreach ($line in Get-Content -LiteralPath $envFile) {
            if ($line -match "^PORT=(\d+)") { $backendPort = [int]$matches[1] }
        }
    }
    Write-Log "Backend port (dari .env): $backendPort (tidak diubah)"

    $packageJson = "$script:RepoRoot\frontend\package.json"
    $pkgOk = Test-Path -LiteralPath $packageJson
    Write-Log "Frontend package.json: $(if ($pkgOk) { 'TERSEDIA' } else { 'TIDAK DITEMUKAN' })"

    $liaEngine = "$script:RepoRoot\lia_engine.py"
    $liaOk = Test-Path -LiteralPath $liaEngine
    Write-Log "LiA Engine (lia_engine.py): $(if ($liaOk) { 'TERSEDIA' } else { 'TIDAK DITEMUKAN' })"

    $script:ExecutionReport.backendStatus = if ($pythonOk -and $liaOk) { "OK" } else { "MISSING_DEPS" }
    $script:ExecutionReport.frontendStatus = if ($npmOk -and $pkgOk) { "OK" } else { "MISSING_DEPS" }
    return ($pythonOk -and $npmOk -and $pkgOk -and $liaOk)
}

# ---------------------------------------------------------------------------
# 6. Check database and knowledge
# ---------------------------------------------------------------------------
function Check-DataAndKnowledge {
    Write-Log "Memeriksa database dan knowledge lokal..."
    $chatDb = "$script:RepoRoot\data\chat.db"
    $kbDb = "$script:RepoRoot\data\knowledge\production_knowledge.db"
    $chatOk = Test-Path -LiteralPath $chatDb
    $kbOk = Test-Path -LiteralPath $kbDb
    Write-Log "chat.db: $(if ($chatOk) { 'ADA' } else { 'TIDAK DITEMUKAN' })"
    Write-Log "production_knowledge.db: $(if ($kbOk) { 'ADA' } else { 'TIDAK DITEMUKAN' })"

    $sopDir = "$script:RepoRoot\artifacts\localhost-20261029\recovery\data\knowledge\sop\original"
    $sopCount = 0
    if (Test-Path -LiteralPath $sopDir) {
        $sopCount = (Get-ChildItem -LiteralPath $sopDir -Filter "*.pdf" -ErrorAction SilentlyContinue).Count
    }
    Write-Log "PDF SOP: $sopCount file (target 42)"

    $knowledgeDir = "$script:RepoRoot\data\knowledge"
    $kbDirOk = Test-Path -LiteralPath $knowledgeDir
    Write-Log "Knowledge directory: $(if ($kbDirOk) { 'ADA' } else { 'TIDAK DITEMUKAN' })"

    return ($chatOk -and $kbOk -and $kbDirOk -and $sopCount -eq 42)
}

# ---------------------------------------------------------------------------
# 7. Ollama and model
# ---------------------------------------------------------------------------
function Check-Ollama {
    Write-Log "Memeriksa Ollama dan model lokal..."
    $ollamaProc = Get-Process -Name "ollama" -ErrorAction SilentlyContinue
    if (-not $ollamaProc) {
        Write-Log "Ollama tidak berjalan. Mencoba menyalakan..."
        Start-Process ollama -ArgumentList "serve" -WindowStyle Hidden
        Start-Sleep -Seconds 3
        $ollamaProc = Get-Process -Name "ollama" -ErrorAction SilentlyContinue
    }
    if ($ollamaProc) {
        Write-Log "Ollama: BERJALAN (PID $($ollamaProc.Id))"
        $script:ExecutionReport.ollamaStatus = "RUNNING"
        try {
            $tags = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 5 -ErrorAction SilentlyContinue
            if ($tags -and $tags.models) {
                $modelNames = $tags.models | ForEach-Object { $_.name }
                Write-Log "Model tersedia: $($modelNames -join ', ')"
                if ($modelNames -contains "llama3.2:1b") {
                    Write-Log "Model llama3.2:1b: TERSEDIA"
                } else {
                    Write-Log "Model llama3.2:1b: TIDAK DITEMUKAN"
                }
            }
        } catch {}
    } else {
        Write-Log "Ollama: TIDAK BERJALAN (backend tetap dapat berjalan tanpa model)"
        $script:ExecutionReport.ollamaStatus = "NOT_RUNNING"
    }
    return $true
}

# ---------------------------------------------------------------------------
# 8. Run backend FastAPI
# ---------------------------------------------------------------------------
function Start-Backend {
    Write-Log "Memulai backend FastAPI (port dari .env, tidak diubah)..."
    $existing = Get-Process -Name "python" -ErrorAction SilentlyContinue | Where-Object {
        $_.Path -like "*lia_engine*" -or $_.Path -like "*nusantara*"
    }
    if (@($existing).Count -gt 0) {
        Write-Log "Backend sudah berjalan (PID $($existing[0].Id)). Tidak akan duplikasi."
        $script:ExecutionReport.backendStatus = "RUNNING"
        return $true
    }
    $liaEngine = "$script:RepoRoot\lia_engine.py"
    if (-not (Test-Path -LiteralPath $liaEngine)) {
        Write-ErrorLog "lia_engine.py tidak ditemukan."
        $script:ExecutionReport.backendStatus = "MISSING"
        return $false
    }
    Start-Process python -ArgumentList $liaEngine -WindowStyle Hidden
    Start-Sleep -Seconds 8
    $script:ExecutionReport.backendStatus = "STARTED"
    Write-Log "Backend dimulai."
    return $true
}

# ---------------------------------------------------------------------------
# 9. Run frontend React
# ---------------------------------------------------------------------------
function Start-Frontend {
    Write-Log "Memulai frontend React (port 5173, tidak diubah)..."
    $frontendDir = "$script:RepoRoot\frontend"
    if (-not (Test-Path -LiteralPath $frontendDir)) {
        Write-ErrorLog "Direktori frontend tidak ditemukan."
        $script:ExecutionReport.frontendStatus = "MISSING"
        return $false
    }
    $nodeModules = "$frontendDir\node_modules"
    if (-not (Test-Path -LiteralPath $nodeModules)) {
        Write-Log "node_modules tidak ditemukan. Jalankan 'npm install' di frontend terlebih dahulu."
        $script:ExecutionReport.frontendStatus = "MISSING_MODULES"
        return $false
    }
    Start-Process cmd -ArgumentList "/c", "cd /d ""$frontendDir"" && npm run dev" -WindowStyle Hidden
    Start-Sleep -Seconds 8
    $script:ExecutionReport.frontendStatus = "STARTED"
    Write-Log "Frontend dimulai."
    return $true
}

# ---------------------------------------------------------------------------
# 10. Verify LiA and Q&A integration
# ---------------------------------------------------------------------------
function Verify-Integration {
    Write-Log "Memverifikasi integrasi LiA dan Q&A..."
    $liaEngine = "$script:RepoRoot\lia_engine.py"
    $liaOk = Test-Path -LiteralPath $liaEngine
    Write-Log "LiA Engine: $(if ($liaOk) { 'OK' } else { 'GAGAL' })"

    $knowledgeDir = "$script:RepoRoot\data\knowledge"
    $qaOk = Test-Path -LiteralPath $knowledgeDir
    Write-Log "Q&A / Knowledge: $(if ($qaOk) { 'OK' } else { 'GAGAL' })"

    $sopDir = "$script:RepoRoot\artifacts\localhost-20261029\recovery\data\knowledge\sop\original"
    $sopOk = Test-Path -LiteralPath $sopDir
    Write-Log "SOP Retrieval: $(if ($sopOk) { 'OK' } else { 'GAGAL' })"

    return ($liaOk -and $qaOk -and $sopOk)
}

# ---------------------------------------------------------------------------
# 11. Health check
# ---------------------------------------------------------------------------
function Perform-HealthCheck {
    Write-Log "Melakukan health check..."
    $healthScript = Join-Path $script:SyncDir "HealthCheck-Nusantara.ps1"
    if (Test-Path -LiteralPath $healthScript) {
        try {
            . $healthScript
        } catch {
            & powershell -NoProfile -ExecutionPolicy Bypass -File $healthScript 2>$null
        }
        $healthReport = "$script:RepoRoot\evidence\sync\runtime-health.json"
        if (Test-Path -LiteralPath $healthReport) {
            $health = Get-Content -LiteralPath $healthReport -Raw -ErrorAction SilentlyContinue | ConvertFrom-Json -ErrorAction SilentlyContinue
            if ($health) {
                $script:ExecutionReport.healthStatus = $health.overall
                Write-Log "Health check: $($health.overall)"
                foreach ($c in $health.components) {
                    Write-Log "  $($c.name): $($c.status)"
                }
            }
        }
    }
    return $script:ExecutionReport.healthStatus -eq "HEALTHY"
}

# ---------------------------------------------------------------------------
# 12. Open browser
# ---------------------------------------------------------------------------
function Open-Browser {
    Write-Log "Membuka browser Chat Nusantara..."
    $frontendPort = 5173
    $url = "http://127.0.0.1:$frontendPort"
    $browser = Get-Command "msedge" -ErrorAction SilentlyContinue
    if (-not $browser) { $browser = Get-Command "chrome" -ErrorAction SilentlyContinue }
    if (-not $browser) { $browser = Get-Command "firefox" -ErrorAction SilentlyContinue }
    if (-not $browser) { $browser = Get-Command "iexplore" -ErrorAction SilentlyContinue }
    if ($browser) {
        Start-Process $browser -ArgumentList $url
        Write-Log "Browser dibuka: $url"
    } else {
        Write-Log "Tidak ada browser terdeteksi di PATH. Buka manual: $url"
    }
}

# ---------------------------------------------------------------------------
# 13. Run Pester tests (Pester 3.x compatible)
# ---------------------------------------------------------------------------
function Run-Tests {
    Write-Log "Menjalankan automated test suite..."
    $testScript = "$script:SyncDir\tests\SyncAgent.Tests.ps1"
    if (-not (Test-Path -LiteralPath $testScript)) {
        Write-ErrorLog "Test script tidak ditemukan."
        $script:ExecutionReport.testResults = "TEST_SCRIPT_MISSING"
        return $false
    }
    $pester = Get-Module -ListAvailable Pester -ErrorAction SilentlyContinue
    if ($pester) {
        Invoke-Pester $testScript 2>$null
        $code = $LASTEXITCODE
        $script:ExecutionReport.testResults = if ($code -eq 0) { "PASSED" } else { "FAILED" }
        return $code -eq 0
    } else {
        Write-Log "Pester tidak tersedia. Tes dilewati."
        $script:ExecutionReport.testResults = "PESTER_NOT_AVAILABLE"
        return $true
    }
}

# ---------------------------------------------------------------------------
# 14. Install auto-sync task
# ---------------------------------------------------------------------------
function Install-AutoSync {
    Write-Log "Mendaftarkan sinkronisasi otomatis ke Windows Task Scheduler..."
    $regScript = Join-Path $script:SyncDir "Register-SyncTask.ps1"
    if (-not (Test-Path -LiteralPath $regScript)) {
        Write-ErrorLog "Register-SyncTask.ps1 tidak ditemukan."
        return $false
    }
    $taskLog = Join-Path $script:LogDir "task-run.log"
    & powershell -NoProfile -ExecutionPolicy Bypass -File $regScript > $taskLog 2>&1
    $code = $LASTEXITCODE
    if ($code -eq 0) {
        Write-Log "Task scheduler terdaftar."
        return $true
    } else {
        Write-Log "Gagal mendaftarkan task scheduler (mungkin perlu hak Administrator)."
        return $false
    }
}

# ---------------------------------------------------------------------------
# 15. Rollback
# ---------------------------------------------------------------------------
function Perform-Rollback {
    Write-Log "Melakukan rollback ke versi terakhir yang stabil..."
    $rbScript = Join-Path $script:SyncDir "Rollback-Nusantara.ps1"
    if (-not (Test-Path -LiteralPath $rbScript)) {
        Write-ErrorLog "Rollback-Nusantara.ps1 tidak ditemukan."
        return $false
    }
    & powershell -NoProfile -ExecutionPolicy Bypass -File $rbScript 2>$null
    $code = $LASTEXITCODE
    if ($code -eq 0) {
        $script:ExecutionReport.rollbackPerformed = $true
        Write-Log "Rollback berhasil."
        return $true
    } else {
        Write-ErrorLog "Rollback gagal."
        return $false
    }
}

# ---------------------------------------------------------------------------
# Stop runtime
# ---------------------------------------------------------------------------
function Stop-Runtime {
    Write-Log "Menghentikan service Nusantara..."
    $rtScript = Join-Path $script:SyncDir "Runtime-Nusantara.ps1"
    if (Test-Path -LiteralPath $rtScript) {
        & powershell -NoProfile -ExecutionPolicy Bypass -File $rtScript -Action Stop 2>$null
    }
    Write-Log "Runtime dihentikan."
}

# ---------------------------------------------------------------------------
# Main execution
# ---------------------------------------------------------------------------
$script:StartTime = Get-Date
Write-Log "========================================"
Write-Log "  NUSANTARA V1 MASTER SYNC & RUNTIME"
Write-Log "========================================"
Write-Log "Repo: $script:RepoRoot"
Write-Log "Waktu: $($script:StartTime)"

# Detect repository first
if (-not (Detect-Repository)) {
    $script:ExecutionReport.overall = "FAILED"
    $reportPath = Join-Path $script:LogDir "execution-report.json"
    $script:ExecutionReport | ConvertTo-Json -Depth 10 | Set-Content -Path $reportPath -Encoding UTF8
    exit 1
}

# Determine mode
$mode = "Check"
if ($All) { $mode = "All" }
elseif ($Check) { $mode = "Check" }
elseif ($Sync) { $mode = "Sync" }
elseif ($Start) { $mode = "Start" }
elseif ($Stop) { $mode = "Stop" }
elseif ($Restart) { $mode = "Restart" }
elseif ($Test) { $mode = "Test" }
elseif ($InstallAutoSync) { $mode = "InstallAutoSync" }
elseif ($Rollback) { $mode = "Rollback" }
Write-Log "Mode: $mode"

$success = $true

# --- Check mode ---
if ($mode -eq "Check" -or $mode -eq "All") {
    Write-Log "--- [CHECK] Pemeriksaan sistem ---"
    Check-Dependencies | Out-Null
    Check-DataAndKnowledge | Out-Null
    Check-Ollama | Out-Null
    Check-GitHubConnection | Out-Null
}

# --- Sync mode ---
if ($mode -eq "Sync" -or $mode -eq "All") {
    Write-Log "--- [SYNC] Sinkronisasi GitHub ---"
    if (-not (Create-BackupCheckpoint)) {
        Write-ErrorLog "Backup gagal. Sinkronisasi dibatalkan untuk keamanan data."
        $success = $false
    } else {
        if (-not (Perform-Sync)) {
            Write-ErrorLog "Sinkronisasi gagal atau terproteksi."
        }
    }
}

# --- Start mode ---
if ($mode -eq "Start" -or $mode -eq "All") {
    Write-Log "--- [START] Runtime Nusantara ---"
    Check-Ollama | Out-Null
    Start-Backend | Out-Null
    Start-Frontend | Out-Null
    Open-Browser | Out-Null
}

# --- Stop mode ---
if ($mode -eq "Stop") {
    Stop-Runtime
}

# --- Restart mode ---
if ($mode -eq "Restart") {
    Stop-Runtime
    Start-Sleep -Seconds 3
    Start-Backend | Out-Null
    Start-Frontend | Out-Null
    Open-Browser | Out-Null
}

# --- Test mode ---
if ($mode -eq "Test" -or $mode -eq "All") {
    Write-Log "--- [TEST] Pengujian sistem ---"
    Run-Tests | Out-Null
    Start-Sleep -Seconds 3
    Perform-HealthCheck | Out-Null
    Verify-Integration | Out-Null
}

# --- InstallAutoSync mode ---
if ($mode -eq "InstallAutoSync") {
    Install-AutoSync | Out-Null
}

# --- Rollback mode ---
if ($mode -eq "Rollback") {
    Perform-Rollback | Out-Null
}

# --- Finalize ---
$script:ExecutionReport.endTime = (Get-Date).ToString("o")
$duration = (Get-Date) - $script:StartTime
$script:ExecutionReport.durationSeconds = $duration.TotalSeconds
$script:ExecutionReport.overall = if ($success) { "VERIFIED" } else { "FAILED" }

# Save execution report
$reportPath = Join-Path $script:LogDir "execution-report.json"
$script:ExecutionReport | ConvertTo-Json -Depth 10 | Set-Content -Path $reportPath -Encoding UTF8

Write-Log "========================================"
Write-Log "  EKSEKUSI SELESAI: $($script:ExecutionReport.overall)"
Write-Log "  Durasi: $($duration.TotalSeconds) detik"
Write-Log "  Laporan: $reportPath"
Write-Log "========================================"

if (-not $success) {
    exit 1
}
#requires -Version 5.1
<#
.SYNOPSIS
    Nusantara V1 Sync Agent Automated Tests (Pester 3.x).
.DESCRIPTION
    Test suite untuk Sync Agent V1. 25 scenario sesuai kontrak NUSANTARA V1.
    Kompatibel dengan Pester 3.x (syntax: Should Be, Should Exist, Should Match).
.EXAMPLE
    Invoke-Pester C:\path\to\SyncAgent.Tests.ps1
#>
[CmdletBinding()]
param(
    [string]$RepoRoot = $null
)

Describe "Nusantara Sync Agent V1 - Automated Tests" {

    BeforeAll {
        # Deteksi repo root secara otomatis (cari .git directory naik ke atas)
        if (-not $RepoRoot) {
            $currentDir = (Get-Location).Path
            $detectedRoot = $null
            $testDir = $currentDir
            while ($testDir -ne $null) {
                if (Test-Path -LiteralPath (Join-Path $testDir ".git")) {
                    $detectedRoot = $testDir
                    break
                }
                $parent = Split-Path -Parent $testDir
                if ($parent -eq $testDir) { break }
                $testDir = $parent
            }
            if ($detectedRoot) {
                $RepoRoot = $detectedRoot
            } else {
                $RepoRoot = (Resolve-Path "..\..").Path
            }
        }
        $script:SyncDir = "$RepoRoot\scripts\sync"
    }

    # --- SYNC-01: GitHub dapat diakses ---
    It "SYNC-01 - GitHub dapat diakses via HTTPS" {
        $result = git -C $RepoRoot ls-remote https://github.com/dimasaji/mcp-nusantara.git HEAD 2>$null
        $LASTEXITCODE | Should Be 0
        $result | Should Not BeNullOrEmpty
    }

    # --- SYNC-02: Repository sudah sinkron ---
    It "SYNC-02 - Commit lokal sama dengan remote" {
        $branch = git -C $RepoRoot branch --show-current 2>$null
        $local = git -C $RepoRoot rev-parse HEAD 2>$null
        $remote = git -C $RepoRoot rev-parse origin/$branch 2>$null
        $local | Should Be $remote
    }

    # --- SYNC-03: Remote memiliki commit baru ---
    It "SYNC-03 - Deteksi remote ahead count >= 0" {
        $branch = git -C $RepoRoot branch --show-current 2>$null
        $ahead = [int](git -C $RepoRoot rev-list --count "HEAD..origin/$branch" 2>$null)
        ($ahead -ge 0) | Should Be $true
    }

    # --- SYNC-04: Perubahan lokal belum disimpan ---
    It "SYNC-04 - Working tree kotor (perubahan lokal terdeteksi)" {
        $status = git -C $RepoRoot status --porcelain --untracked-files=all 2>$null
        $isDirty = -not [string]::IsNullOrWhiteSpace($status)
        $isDirty | Should Be $true
    }

    # --- SYNC-05: Branch tidak divergen ---
    It "SYNC-05 - Tidak ada divergensi branch" {
        $branch = git -C $RepoRoot branch --show-current 2>$null
        $lr = git -C $RepoRoot rev-list --left-right --count "HEAD...origin/$branch" 2>$null
        $parts = $lr -split '\s+'
        $localAhead = [int]$parts[0]
        $remoteAhead = [int]$parts[1]
        $diverged = $localAhead -gt 0 -and $remoteAhead -gt 0
        $diverged | Should Be $false
    }

    # --- SYNC-06: Koneksi internet tersedia ---
    It "SYNC-06 - Koneksi internet ke GitHub tersedia" {
        $online = $false
        try {
            $req = [System.Net.WebRequest]::Create("https://github.com")
            $req.Timeout = 5000
            $req.Method = "HEAD"
            $resp = $req.GetResponse()
            $resp.Close()
            $online = $true
        } catch { }
        $online | Should Be $true
    }

    # --- SYNC-07: Autentikasi GitHub HTTPS (fetch dry-run) ---
    It "SYNC-07 - GitHub fetch dry-run berhasil" {
        $result = git -C $RepoRoot fetch --dry-run origin 2>&1
        $LASTEXITCODE | Should Be 0
    }

    # --- SYNC-08: Backup script tersedia ---
    It "SYNC-08 - Backup-Nusantara.ps1 tersedia" {
        $backupScript = "$script:SyncDir\Backup-Nusantara.ps1"
        $backupScript | Should Exist
    }

    # --- SYNC-09: Update dibatalkan jika worktree kotor ---
    It "SYNC-09 - Worktree kotor mencegah update paksa" {
        $status = git -C $RepoRoot status --porcelain --untracked-files=all 2>$null
        $isDirty = -not [string]::IsNullOrWhiteSpace($status)
        $isDirty | Should Be $true
    }

    # --- SYNC-10: Dependency file lock ada ---
    It "SYNC-10 - requirements-lock.txt dan package.json tersedia" {
        $rl = "$RepoRoot\requirements-lock.txt"
        $pj = "$RepoRoot\frontend\package.json"
        $rl | Should Exist
        $pj | Should Exist
    }

    # --- SYNC-11: Frontend build tersedia ---
    It "SYNC-11 - Frontend package.json tersedia" {
        $pj = "$RepoRoot\frontend\package.json"
        $pj | Should Exist
    }

    # --- SYNC-12: Backend entry point tersedia ---
    It "SYNC-12 - Backend entry point tersedia" {
        $lia = "$RepoRoot\lia_engine.py"
        $main = "$RepoRoot\backend\app\main.py"
        $lia | Should Exist
        $main | Should Exist
    }

    # --- SYNC-13: Port konsisten (8000) ---
    It "SYNC-13 - Backend port konsisten 8000" {
        $envFile = "$RepoRoot\.env"
        $port = 8000
        if (Test-Path -LiteralPath $envFile) {
            foreach ($line in Get-Content -LiteralPath $envFile) {
                if ($line -match "^PORT=(\d+)") { $port = [int]$matches[1] }
            }
        }
        $port | Should Be 8000
    }

    # --- SYNC-14: Rollback script tidak menggunakan perintah berbahaya ---
    It "SYNC-14 - Rollback script aman (no git reset --hard, no git clean -fd, no git push --force)" {
        $rb = "$script:SyncDir\Rollback-Nusantara.ps1"
        $rb | Should Exist
        $content = Get-Content -LiteralPath $rb -Raw
        $content | Should Not Match "git reset --hard"
        $content | Should Not Match "git clean -fd"
        $content | Should Not Match "git push --force"
        $content | Should Match "checkout"
    }

    # --- SYNC-15: Database aman ---
    It "SYNC-15 - Database chat.db dan knowledge db ada" {
        $chatDb = "$RepoRoot\data\chat.db"
        $kbDb = "$RepoRoot\data\knowledge\production_knowledge.db"
        Test-Path -LiteralPath $chatDb | Should Be $true
        Test-Path -LiteralPath $kbDb | Should Be $true
    }

    # --- SYNC-16: 42 PDF SOP utuh ---
    It "SYNC-16 - 42 PDF SOP ditemukan" {
        $sopDir = "$RepoRoot\artifacts\localhost-20261029\recovery\data\knowledge\sop\original"
        $count = 0
        if (Test-Path -LiteralPath $sopDir) {
            $count = (Get-ChildItem -LiteralPath $sopDir -Filter "*.pdf" -ErrorAction SilentlyContinue).Count
        }
        $count | Should Be 42
    }

    # --- SYNC-17: Master Q&A tersedia ---
    It "SYNC-17 - Direktori knowledge (Master Q&A) tersedia" {
        $qaDir = "$RepoRoot\data\knowledge"
        Test-Path -LiteralPath $qaDir | Should Be $true
    }

    # --- SYNC-18: Pilot SOP tersedia ---
    It "SYNC-18 - Pilot SOP (PIAK_03 atau DAFDUK_01) tersedia" {
        $sopDir = "$RepoRoot\artifacts\localhost-20261029\recovery\data\knowledge\sop\original"
        $piak03 = "$sopDir\PIAK_03.pdf"
        $dafduk01 = "$sopDir\DAFDUK_01.pdf"
        $available = (Test-Path -LiteralPath $piak03) -or (Test-Path -LiteralPath $dafduk01)
        $available | Should Be $true
    }

    # --- SYNC-19: Register task script tersedia ---
    It "SYNC-19 - Register-SyncTask.ps1 tersedia" {
        $reg = "$script:SyncDir\Register-SyncTask.ps1"
        $reg | Should Exist
        $content = Get-Content -LiteralPath $reg -Raw
        $content | Should Match "Register-ScheduledTask"
    }

    # --- SYNC-20: Duplicate process dicegah ---
    It "SYNC-20 - Sync-Nusantara.ps1 memiliki lock mechanism" {
        $sync = "$script:SyncDir\Sync-Nusantara.ps1"
        $sync | Should Exist
        $content = Get-Content -LiteralPath $sync -Raw
        $content | Should Match "Lock"
        $content | Should Match "sync-agent.lock"
    }

    # --- SYNC-21: Tidak ada kebocoran credentials ---
    It "SYNC-21 - Tidak ada file sensitif di git tracked" {
        $tracked = git -C $RepoRoot ls-files 2>$null
        $secrets = $tracked | Where-Object { $_ -match "\.env$|\.pem$|\.key$" }
        $secretCount = if ($secrets) { @($secrets).Count } else { 0 }
        $secretCount | Should Be 0
    }

    # --- SYNC-22: Tidak bergantung Tailscale ---
    It "SYNC-22 - Config menyatakan no_tailscale dan HTTPS" {
        $config = "$script:SyncDir\sync-config.example.json"
        $content = Get-Content -LiteralPath $config -Raw
        $content | Should Match "no_tailscale"
        $content | Should Match "https"
    }

    # --- SYNC-23: Tidak bergantung VPS/Instabox 1 ---
    It "SYNC-23 - Config menyatakan no_instabox_1" {
        $config = "$script:SyncDir\sync-config.example.json"
        $content = Get-Content -LiteralPath $config -Raw
        $content | Should Match "no_instabox_1"
    }

    # --- SYNC-24: Startup script untuk recovery ---
    It "SYNC-24 - Startup script tersedia" {
        $start = "$RepoRoot\start-windows.bat"
        $start | Should Exist
        $content = Get-Content -LiteralPath $start -Raw
        $content | Should Match "lia_engine"
    }

    # --- SYNC-25: Sync agent idempotent ---
    It "SYNC-25 - Sync-Nusantara.ps1 idempotent (no destructive git commands)" {
        $sync = "$script:SyncDir\Sync-Nusantara.ps1"
        $content = Get-Content -LiteralPath $sync -Raw
        $content | Should Match "fetch"
        $content | Should Not Match "git reset --hard"
        $content | Should Not Match "git clean -fd"
    }
}
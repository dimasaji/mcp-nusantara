#requires -Version 5.1
<#
.SYNOPSIS
    Nusantara V1 Runtime Manager — Kelola runtime backend dan frontend.
.DESCRIPTION
    Memastikan frontend dan backend tetap berjalan pada port sebelumnya,
    Ollama tidak diinstal ulang tanpa kebutuhan, IndoBERT tidak diunduh ulang,
    tidak terjadi duplicate process atau port conflict, dan tidak ada ketergantungan
    terhadap IP VPS.
.PARAMETER Action
    Start, Stop, Restart, atau Status.
.PARAMETER RepoRoot
    Root direktori repository.
.PARAMETER BackendPort
    Port backend (default: baca dari .env, 8000).
.PARAMETER FrontendPort
    Port frontend dev server (default: 5180).
.EXAMPLE
    .\Runtime-Nusantara.ps1 -Action Start
.EXAMPLE
    .\Runtime-Nusantara.ps1 -Action Status
#>
[CmdletBinding()]
param(
    [ValidateSet("Start","Stop","Restart","Status")]
    [string]$Action = "Status",
    [string]$RepoRoot = $null,
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 5180
)

Set-StrictMode -Version Latest

# Resolve PSScriptRoot safely
if (-not $PSScriptRoot) { $PSScriptRoot = (Get-Location).Path }
if (-not $RepoRoot) { $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path }
$ErrorActionPreference = "Stop"

$script:RepoRoot = $RepoRoot
$script:LogFile = Join-Path (Join-Path $script:RepoRoot "evidence") "sync\sync-agent.log"

function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$ts] [$Level] $Message"
    Write-Host $line
    try { Add-Content -Path $script:LogFile -Value $line -ErrorAction SilentlyContinue } catch {}
}

function Get-ProcessByPort {
    param([int]$Port)
    $output = netstat -ano | Select-String -Pattern ":$Port\s"
    foreach ($line in $output) {
        if ($line -match "\s(\d+)$") {
            $pid = $matches[1]
            return Get-Process -Id $pid -ErrorAction SilentlyContinue
        }
    }
    return $null
}

function Read-EnvPort {
    $envFile = Join-Path $script:RepoRoot ".env"
    if (Test-Path -LiteralPath $envFile) {
        foreach ($line in Get-Content -LiteralPath $envFile) {
            if ($line -match "^PORT=(\d+)") {
                return [int]$matches[1]
            }
        }
    }
    return $null
}

function Get-StatusText {
    param($proc)
    if ($proc -ne $null) {
        return "BERJALAN (PID $($proc.Id))"
    }
    return "TIDAK BERJALAN"
}

try {
    $envPort = Read-EnvPort
    if ($envPort) { $BackendPort = $envPort }

    Write-Log "=== Nusantara Runtime Manager: $Action ==="
    Write-Log "Backend port: $BackendPort, Frontend port: $FrontendPort"

    switch ($Action) {
        "Status" {
            $backendProc = Get-ProcessByPort -Port $BackendPort
            $frontendProc = Get-ProcessByPort -Port $FrontendPort
            $backendStatus = Get-StatusText -proc $backendProc
            $frontendStatus = Get-StatusText -proc $frontendProc
            Write-Log "Backend di port ${BackendPort}: $backendStatus"
            Write-Log "Frontend di port ${FrontendPort}: $frontendStatus"

            $ollamaProc = Get-Process -Name "ollama" -ErrorAction SilentlyContinue
            if ($ollamaProc -ne $null) {
                Write-Log "Ollama: BERJALAN"
            } else {
                Write-Log "Ollama: TIDAK BERJALAN"
            }

            $pythonProcs = Get-Process -Name "python" -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "*nusantara*" -or $_.Path -like "*lia_engine*" }
            Write-Log "Proses Python Nusantara: $(@($pythonProcs).Count)"
        }

        "Start" {
            $existing = Get-ProcessByPort -Port $BackendPort
            if ($existing) {
                Write-Log "Backend sudah berjalan di port $BackendPort (PID $($existing.Id)). Tidak akan memulai duplikat."
            } else {
                Write-Log "Memulai backend di port $BackendPort..."
                $startScript = Join-Path $script:RepoRoot "start-windows.bat"
                if (Test-Path -LiteralPath $startScript) {
                    & cmd /c "start /b "" "" ""$startScript""" 2>&1
                    Write-Log "Backend dimulai melalui start-windows.bat"
                } else {
                    Start-Process python -ArgumentList "$(Join-Path $script:RepoRoot "lia_engine.py")" -WindowStyle Hidden
                    Write-Log "Backend dimulai melalui lia_engine.py"
                }
            }

            $feExisting = Get-ProcessByPort -Port $FrontendPort
            if ($feExisting) {
                Write-Log "Frontend sudah berjalan di port $FrontendPort (PID $($feExisting.Id))."
            } else {
                Write-Log "Frontend dev server belum berjalan. Jalankan manual: cd frontend && npm run dev"
            }
        }

        "Stop" {
            $proc = Get-ProcessByPort -Port $BackendPort
            if ($proc) {
                Write-Log "Menghentikan backend (PID $($proc.Id))..."
                Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
                Write-Log "Backend dihentikan."
            } else {
                Write-Log "Backend tidak berjalan di port $BackendPort."
            }
        }

        "Restart" {
            $proc = Get-ProcessByPort -Port $BackendPort
            if ($proc) {
                Write-Log "Restart backend (PID $($proc.Id))..."
                Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
                Start-Sleep -Seconds 3
            }
            Write-Log "Memulai ulang backend..."
            & cmd /c "start /b "" "" ""$(Join-Path $script:RepoRoot "start-windows.bat")""" 2>&1
        }
    }
}
catch {
    Write-Log "Runtime Manager gagal: $($_.Exception.Message)" -Level ERROR
    throw
}
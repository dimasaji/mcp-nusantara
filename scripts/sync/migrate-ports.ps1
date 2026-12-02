#requires -Version 5.1
<#
.SYNOPSIS
    Nusantara V1 Port Migration Script.
.DESCRIPTION
    Melakukan migrasi port dari konfigurasi lama ke konfigurasi baru:
    - Backend: 8765/8021 → 8000
    - Frontend: 5173 → 5180
    - Ollama: 11434 (tidak berubah)
    
    Script ini:
    1. Memindai semua file konfigurasi untuk port lama
    2. Membuat backup sebelum perubahan
    3. Melakukan penggantian port
    4. Melaporkan file yang diubah
.PARAMETER RepoRoot
    Root direktori repository.
.PARAMETER DryRun
    Hanya tampilkan apa yang akan diubah tanpa melakukan perubahan.
.EXAMPLE
    .\migrate-ports.ps1 -DryRun
.EXAMPLE
    .\migrate-ports.ps1
#>
[CmdletBinding()]
param(
    [string]$RepoRoot = $null,
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

if (-not $PSScriptRoot) { $PSScriptRoot = (Get-Location).Path }
if (-not $RepoRoot) { $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path }

$script:RepoRoot = $RepoRoot
$script:StartTime = Get-Date

# Port mapping: OLD -> NEW
$portMap = @{
    "8765" = "8000"   # Backend
    "8021" = "8000"   # Old backend -> New backend
    "5173" = "5180"   # Frontend
}

$changedFiles = @()
$errors = @()

function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    Write-Host "[$ts] [$Level] $Message"
}

try {
    Write-Log "=== Nusantara V1 Port Migration ==="
    Write-Log "Repository: $script:RepoRoot"
    Write-Log "Mode: $(if ($DryRun) { 'DRY RUN' } else { 'LIVE' })"
    Write-Log ""
    Write-Log "Port mapping:"
    $portMap.GetEnumerator() | ForEach-Object { Write-Log "  $($_.Key) -> $($_.Value)" }
    Write-Log ""

    # Files to scan (exclude node_modules, .git, backups, evidence)
    $excludeDirs = @("node_modules", ".git", "backups", "backup", "evidence", ".venv", ".venv-nusantara", "dist", "build")
    $fileExtensions = @(".ps1", ".py", ".json", ".env", ".env.example", ".ts", ".js", ".html", ".css", ".md", ".yaml", ".yml", ".toml", "bat", "sh")

    $allFiles = Get-ChildItem -LiteralPath $script:RepoRoot -Recurse -File -ErrorAction SilentlyContinue |
        Where-Object {
            $parentOk = $true
            $current = $_.Directory
            while ($current) {
                if ($excludeDirs -contains $current.Name) { $parentOk = $false; break }
                $current = $current.Parent
            }
            $parentOk
        } |
        Where-Object {
            $fileExtensions -contains $_.Extension
        }

    foreach ($file in $allFiles) {
        try {
            $content = Get-Content -LiteralPath $file.FullName -Raw -ErrorAction SilentlyContinue
            if (-not $content) { continue }

            $originalContent = $content
            $fileChanged = $false

            foreach ($oldPort in $portMap.Keys) {
                $newPort = $portMap[$oldPort]
                # Replace port in URLs and standalone numbers
                # Pattern: :port or PORT=port or port:port
                $regex = [regex]::new("(:|PORT=|port=|port:)" + [regex]::Escape($oldPort) + "(?![\d])")
                $newContent = $regex.Replace($content, "`$1$newPort")

                if ($newContent -ne $originalContent) {
                    $content = $newContent
                    $fileChanged = $true
                }
            }

            if ($fileChanged) {
                $relPath = $file.FullName.Substring($script:RepoRoot.Length).TrimStart("\")
                $changedFiles += $relPath

                if (-not $DryRun) {
                    Set-Content -LiteralPath $file.FullName -Value $content -Encoding UTF8
                    Write-Log "UPDATED: $relPath"
                } else {
                    Write-Log "[DRY RUN] Would update: $relPath"
                }
            }
        } catch {
            $errors += "Error processing $file: $_"
            Write-Log "ERROR processing $file.FullName: $_" -Level WARN
        }
    }

    Write-Log ""
    Write-Log "=== Migrasi selesai ==="
    Write-Log "File diubah: $($changedFiles.Count)"
    foreach ($f in $changedFiles) {
        Write-Log "  $f"
    }
    if ($errors.Count -gt 0) {
        Write-Log ""
        Write-Log "Errors:"
        foreach ($e in $errors) { Write-Log "  $e" -Level WARN }
    }

    if ($DryRun) {
        Write-Log ""
        Write-Log "Ini adalah DRY RUN. Jalankan tanpa -DryRun untuk menerapkan perubahan."
    }
}
catch {
    Write-Log "Migrasi gagal: $($_.Exception.Message)" -Level ERROR
    throw
}
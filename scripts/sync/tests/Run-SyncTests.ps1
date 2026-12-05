#requires -Version 5.1
<#
.SYNOPSIS
    Nusantara V1 Run Sync Agent Tests — Jalankan Pester test suite.
.DESCRIPTION
    Jalankan automated test suite untuk Sync Agent V1 menggunakan Pester.
    Jika Pester tidak tersedia, gunakan fallback PowerShell native.
.PARAMETER RepoRoot
    Root direktori repository.
.PARAMETER Output
    Path file output hasil test (JSON).
.EXAMPLE
    .\Run-SyncTests.ps1
.EXAMPLE
    .\Run-SyncTests.ps1 -Output evidence\sync\test-results.json
#>
[CmdletBinding()]
param(
    [string]$RepoRoot = $null,
    [string]$Output = $null,
)

Set-StrictMode -Version Latest

# Resolve PSScriptRoot safely
if (-not $PSScriptRoot) { $PSScriptRoot = (Get-Location).Path }

# Deteksi repo root secara otomatis (cari .git directory naik ke atas)
if (-not $RepoRoot) {
    $testDir = $PSScriptRoot
    $detectedRoot = $null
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
        $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path
    }
}
$ErrorActionPreference = "Continue"

if (-not $Output) { $Output = "$RepoRoot\evidence\sync\test-results.json" }

$script:RepoRoot = $RepoRoot
$script:StartTime = Get-Date
$script:Report = @{
    timestamp = $script:StartTime.ToString("o")
    phase = 9
    phase_name = "AUTOMATED_TESTING"
    total = 0
    passed = 0
    failed = 0
    skipped = 0
    results = @()
    error = $null
}

try {
    $testScript = Join-Path $PSScriptRoot "SyncAgent.Tests.ps1"

    if (-not (Test-Path -LiteralPath $testScript)) {
        throw "Test script tidak ditemukan: $testScript"
    }

    # Coba gunakan Pester jika tersedia
    $pester = Get-Module -ListAvailable Pester -ErrorAction SilentlyContinue
    if ($pester) {
        Write-Host "Menjalankan tes dengan Pester..." -ForegroundColor Cyan
        $config = New-PesterConfiguration
        $config.Run.Path = $testScript
        $config.Run.PassThru = $true
        $config.Output.Verbosity = "Detailed"
        $results = Invoke-Pester -Configuration $config

        $script:Report.total = $results.TotalCount
        $script:Report.passed = $results.PassedCount
        $script:Report.failed = $results.FailedCount
        $script:Report.skipped = $results.SkippedCount

        foreach ($r in $results) {
            $script:Report.results += @{
                name = $r.DescribeName + " :: " + $r.Name
                result = if ($r.Passed) { "Passed" } elseif ($r.Failed) { "Failed" } else { "Skipped" }
                error = $r.ErrorRecord
            }
        }
    }
    else {
        Write-Host "Pester tidak tersedia. Menggunakan fallback native PowerShell..." -ForegroundColor Yellow

        # Fallback: jalankan tes sederhana tanpa Pester
        $scriptBlock = [scriptblock]::Create((Get-Content -LiteralPath $testScript -Raw))
        # Ekstrak blok It dan jalankan
        $content = Get-Content -LiteralPath $testScript -Raw
        $matches = [regex]::Matches($content, 'It "([^"]+)" -Tag "([^"]+)" \{(.*?)\}', 'SingleLine')
        foreach ($m in $matches) {
            $testName = $m.Groups[1].Value
            $testTag = $m.Groups[2].Value
            $testBody = $m.Groups[3].Value
            $script:Report.total++
            try {
                & $scriptBlock
                # Jalankan body tes dalam konteks terpisah
                $sb = [scriptblock]::Create($testBody)
                & $sb
                $script:Report.passed++
                Write-Host "  [PASS] $testName ($testTag)" -ForegroundColor Green
            } catch {
                $script:Report.failed++
                Write-Host "  [FAIL] $testName ($testTag): $($_.Exception.Message)" -ForegroundColor Red
                $script:Report.results += @{
                    name = $testName
                    tag = $testTag
                    result = "Failed"
                    error = $_.Exception.Message
                }
            }
        }
    }

    $duration = (Get-Date) - $script:StartTime
    $script:Report.duration_seconds = $duration.TotalSeconds

    Write-Host ""
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host "  HASIL TEST SYNC AGENT V1" -ForegroundColor Cyan
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host "Total   : $($script:Report.total)"
    Write-Host "Passed  : $($script:Report.passed)" -ForegroundColor Green
    Write-Host "Failed  : $($script:Report.failed)" -ForegroundColor Red
    Write-Host "Skipped : $($script:Report.skipped)"
    Write-Host "Durasi  : $($duration.TotalSeconds) detik"
    Write-Host "========================================" -ForegroundColor Cyan

    # Simpan hasil
    $null = New-Item -ItemType File -Path $Output -Force
    $script:Report | ConvertTo-Json -Depth 10 | Set-Content -Path $Output -Encoding UTF8
    Write-Host "Hasil disimpan ke: $Output"

    if ($script:Report.failed -gt 0) {
        exit 1
    }
}
catch {
    $script:Report.status = "ERROR"
    $script:Report.error = $_.Exception.Message
    Write-Host "Test runner gagal: $($_.Exception.Message)" -ForegroundColor Red
    $script:Report | ConvertTo-Json -Depth 10 | Set-Content -Path $Output -Encoding UTF8
    exit 1
}


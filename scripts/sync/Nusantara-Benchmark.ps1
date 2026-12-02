#requires -Version 5.1
<#
.SYNOPSIS
    Nusantara V1 Master Benchmark PowerShell Wrapper.
.DESCRIPTION
    Wrapper ringan untuk menjalankan Python Master Benchmark Runner.
    Tidak menduplikasi logika Python Runner.
.PARAMETER Smoke
    Smoke test (5 skenario).
.PARAMETER SOP
    Single SOP test.
.PARAMETER SopName
    Nama SOP untuk single test (default: PIAK-03).
.PARAMETER Golden100
    Existing 100 scenario test.
.PARAMETER All
    Full Master Benchmark (320 skenario).
.PARAMETER Resume
    Lanjutkan dari checkpoint terakhir.
.PARAMETER FailedOnly
    Jalankan skenario gagal saja.
.PARAMETER Report
    Generate laporan saja dari hasil yang ada.
.PARAMETER Category
    Jalankan kategori spesifik.
.EXAMPLE
    .\Nusantara-Benchmark.ps1 -Smoke
.EXAMPLE
    .\Nusantara-Benchmark.ps1 -All
.EXAMPLE
    .\Nusantara-Benchmark.ps1 -SOP -SopName PIAK-03
#>
[CmdletBinding()]
param(
    [switch]$Smoke,
    [switch]$SOP,
    [string]$SopName = "PIAK-03",
    [switch]$Golden100,
    [switch]$All,
    [switch]$Resume,
    [switch]$FailedOnly,
    [switch]$Report,
    [string]$Category
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

# Resolve paths
if (-not $PSScriptRoot) { $PSScriptRoot = (Get-Location).Path }
$script:RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path
$script:Runner = Join-Path $script:RepoRoot "scripts\sync\benchmark\run_master_benchmark.py"
$script:Python = Get-Command python -ErrorAction SilentlyContinue

if (-not $script:Python) {
    Write-Host "ERROR: Python tidak ditemukan. Silakan instal Python terlebih dahulu." -ForegroundColor Red
    exit 1
}

if (-not (Test-Path -LiteralPath $script:Runner)) {
    Write-Host "ERROR: Runner tidak ditemukan: $script:Runner" -ForegroundColor Red
    exit 1
}

# Build arguments
$args = @()
if ($Smoke) { $args += "-Smoke" }
if ($SOP) { $args += "-SOP"; if ($SopName) { $args += "-SopName"; $args += $SopName } }
if ($Golden100) { $args += "-Golden100" }
if ($All) { $args += "-All" }
if ($Resume) { $args += "-Resume" }
if ($FailedOnly) { $args += "-FailedOnly" }
if ($Report) { $args += "-Report" }
if ($Category) { $args += "--category"; $args += $Category }

# Default: show help if no args
if ($args.Count -eq 0) {
    & python $script:Runner --help
    exit 0
}

Write-Host "=== Nusantara V1 Master Benchmark ===" -ForegroundColor Cyan
Write-Host "Runner: $script:Runner"
Write-Host "Args: $args"
Write-Host ""

& python $script:Runner @args
$exitCode = $LASTEXITCODE

Write-Host ""
Write-Host "=== Benchmark selesai (exit code: $exitCode) ===" -ForegroundColor Cyan

exit $exitCode
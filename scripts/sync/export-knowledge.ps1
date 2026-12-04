#requires -Version 5.1
<#
.SYNOPSIS
    Nusantara V1 Export Knowledge Database to SQL (untuk transfer via GitHub).
.DESCRIPTION
    Mengekspor SQLite knowledge database ke file teks SQL yang dapat di-commit
    ke GitHub. File .db tidak dapat di-commit karena .gitignore, jadi diekspor
    sebagai teks terlebih dahulu.
.PARAMETER RepoRoot
    Root direktori repository.
.PARAMETER OutputFile
    File output SQL dump (default: evidence/sync/knowledge_export.sql).
.EXAMPLE
    .\export-knowledge.ps1
.EXAMPLE
    .\export-knowledge.ps1 -OutputFile evidence/sync/knowledge_dump.sql
#>
[CmdletBinding()]
param(
    [string]$RepoRoot = $null,
    [string]$OutputFile = "evidence/sync/knowledge_export.sql"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

if (-not $PSScriptRoot) { $PSScriptRoot = (Get-Location).Path }
if (-not $RepoRoot) { $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path }

$script:RepoRoot = $RepoRoot
$script:StartTime = Get-Date

$dbPath = Join-Path $script:RepoRoot "data\knowledge\production_knowledge.db"
$outputPath = Join-Path $script:RepoRoot $OutputFile

try {
    Write-Log "=== Nusantara V1 Export Knowledge Database ==="
    Write-Log "Repository: $script:RepoRoot"
    Write-Log "Database: $dbPath"
    Write-Log "Output: $outputPath"

    if (-not (Test-Path -LiteralPath $dbPath)) {
        Write-Log "ERROR: Database tidak ditemukan: $dbPath" -Level ERROR
        exit 1
    }

    # Gunakan Python untuk export SQLite ke SQL dump
    $python = Get-Command python -ErrorAction SilentlyContinue
    if (-not $python) {
        Write-Log "ERROR: Python tidak ditemukan" -Level ERROR
        exit 1
    }

    $pythonScript = @"
import sqlite3
import json
import sys

db_path = r'$dbPath'
output_path = r'$outputPath'

conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Get all tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()

output_lines = []
output_lines.append("-- Nusantara V1 Knowledge Database Export")
output_lines.append("-- Generated: " + __import__('datetime').datetime.now().isoformat())
output_lines.append("-- Source: " + db_path)
output_lines.append("")

for table in tables:
    table_name = table[0]
    output_lines.append(f"-- Table: {table_name}")
    output_lines.append(f"DELETE FROM {table_name};")
    
    cursor.execute(f"SELECT * FROM {table_name}")
    columns = [desc[0] for desc in cursor.description]
    rows = cursor.fetchall()
    
    for row in rows:
        values = []
        for val in row:
            if val is None:
                values.append("NULL")
            elif isinstance(val, str):
                escaped = val.replace("'", "''")
                values.append(f"'{escaped}'")
            elif isinstance(val, bytes):
                values.append(f"X'{val.hex()}'")
            else:
                values.append(str(val))
        output_lines.append(f"INSERT INTO {table_name} ({','.join(columns)}) VALUES ({','.join(values)});")
    output_lines.append("")

conn.close()

with open(output_path, 'w', encoding='utf-8') as f:
    f.write('\n'.join(output_lines))

print(f"Exported {len(tables)} tables to {output_path}")
"@

    # Escape single quotes in paths for PowerShell
    $dbPathEscaped = $dbPath.Replace("'", "''")
    $outputPathEscaped = $outputPath.Replace("'", "''")
    $pythonScript = $pythonScript.Replace('\$dbPath', "'$dbPathEscaped'")
    $pythonScript = $pythonScript.Replace('\$outputPath', "'$outputPathEscaped'")

    $tempScript = Join-Path $env:TEMP "export_knowledge.py"
    Set-Content -LiteralPath $tempScript -Value $pythonScript -Encoding UTF8

    & python $tempScript

    if ($LASTEXITCODE -eq 0) {
        Write-Log "Export berhasil: $outputPath"
        $fileSize = (Get-Item -LiteralPath $outputPath).Length
        Write-Log "Ukuran: $fileSize bytes"
    } else {
        Write-Log "ERROR: Export gagal (exit code $LASTEXITCODE)" -Level ERROR
        exit 1
    }
}
catch {
    Write-Log "ERROR: $($_.Exception.Message)" -Level ERROR
    exit 1
}
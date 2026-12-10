# Quenting local KLayout bootstrap (Windows)
# Downloads the official portable ZIP into this repository only.
# No administrator rights, global PATH changes, or system installation are used.

[CmdletBinding()]
param(
    [string]$Version = "0.30.13",
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$toolRoot = Join-Path $repoRoot ".tools\klayout"
$installRoot = Join-Path $toolRoot $Version
$exe = Join-Path $installRoot "klayout_app.exe"
$zipPath = Join-Path $toolRoot "klayout-$Version-win64.zip"
$expectedMd5 = "bc6e04053580e863ad6727c3b4055826"
$downloadUrl = "https://www.klayout.org/downloads/Windows/klayout-$Version-win64.zip"

if ($Version -ne "0.30.13") {
    throw "Only the reviewed Windows portable build 0.30.13 is currently pinned. Update this script after validating a newer Windows archive."
}

New-Item -ItemType Directory -Force -Path $toolRoot | Out-Null

$candidate = $null
if ((Test-Path $exe) -and -not $Force) {
    $versionOutput = & $exe -v 2>&1
    if ($LASTEXITCODE -eq 0) {
        $candidate = Get-Item $exe
        Write-Host "KLayout already provisioned locally: $versionOutput"
    }
}

if (-not $candidate) {
    if ($Force) {
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $installRoot
        Remove-Item -Force -ErrorAction SilentlyContinue $zipPath
    }

    Write-Host "Downloading KLayout $Version portable Windows build into $toolRoot ..."
    Invoke-WebRequest -Uri $downloadUrl -OutFile $zipPath

    $actualMd5 = (Get-FileHash -Algorithm MD5 -Path $zipPath).Hash.ToLowerInvariant()
    if ($actualMd5 -ne $expectedMd5) {
        Remove-Item -Force -ErrorAction SilentlyContinue $zipPath
        throw "KLayout archive checksum mismatch. Expected $expectedMd5; received $actualMd5. Archive removed."
    }

    New-Item -ItemType Directory -Force -Path $installRoot | Out-Null
    Expand-Archive -LiteralPath $zipPath -DestinationPath $installRoot -Force
    Remove-Item -Force $zipPath

    $candidate = Get-ChildItem -Path $installRoot -Filter "klayout_app.exe" -File -Recurse | Select-Object -First 1
    if (-not $candidate) {
        throw "The verified archive did not contain klayout_app.exe."
    }

    $versionOutput = & $candidate.FullName -v 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "The locally extracted KLayout executable failed its version probe: $versionOutput"
    }
}

$env:QUENTING_KLAYOUT_EXECUTABLE = $candidate.FullName
$env:PATH = "$(Split-Path $candidate.FullName);$env:PATH"
Write-Host "KLayout ready: $versionOutput"
Write-Host "Executable: $($candidate.FullName)"
Write-Host "This environment is local to this PowerShell process; no system PATH was changed."

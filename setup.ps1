#Requires -Version 5.1
<#
  One-time setup: create the virtualenv and install dependencies.
  Usage:  .\setup.ps1
#>
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

function Find-Python {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source -notlike '*WindowsApps*') { return $cmd.Source }

    $candidates = @(
        "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe",
        "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe",
        "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe",
        "$env:ProgramFiles\Python313\python.exe",
        "$env:ProgramFiles\Python312\python.exe",
        "$env:ProgramFiles\Python311\python.exe"
    )
    foreach ($candidate in $candidates) {
        if (Test-Path $candidate) { return $candidate }
    }
    throw "Python 3.10-3.13 not found. Install it from https://www.python.org/downloads/ and enable 'Add python.exe to PATH'."
}

$python = Find-Python
Write-Host "Using $python"

& $python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install --upgrade pip --quiet
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt

if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
    Write-Host "Created .env - set OPENAI_API_KEY (and MODEL / OPENAI_BASE_URL if needed)."
}

Write-Host ""
Write-Host "Setup complete."
Write-Host "  1. Edit .env"
Write-Host "  2. Run .\run.ps1"

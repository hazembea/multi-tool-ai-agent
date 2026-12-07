#Requires -Version 5.1
<#
  Run the agent.
    .\run.ps1              # Chainlit web GUI on http://127.0.0.1:8000
    .\run.ps1 -Port 8501   # another port
    .\run.ps1 -Cli         # terminal chat instead
#>
param(
    [int]$Port = 8000,
    [switch]$Cli
)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

$python = '.\.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'No .venv found. Run .\setup.ps1 first.' }
if (-not (Test-Path .env)) { throw 'No .env found. Copy .env.example to .env and set OPENAI_API_KEY.' }

if ($Cli) {
    & $python -m src.cli
} else {
    & $python -m chainlit run app.py --host 127.0.0.1 --port $Port
}

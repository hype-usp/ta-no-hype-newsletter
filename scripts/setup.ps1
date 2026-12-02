# Prepara o ambiente Python do projeto. Rode uma vez por máquina:
#   powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    Write-Host "O launcher 'py' não foi encontrado. Instale o Python em python.org e tente de novo."
    exit 1
}

if (-not (Test-Path ".venv")) {
    py -m venv .venv
}

& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install pillow

Write-Host ""
Write-Host "Pronto. Para ativar no terminal: .\.venv\Scripts\Activate.ps1"
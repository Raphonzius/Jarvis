# ─────────────────────────────────────────────────────────────────────────────
# JARVIS — Windows Development Setup (PowerShell)
# Roda no seu PC Windows para configurar o ambiente de desenvolvimento.
# O setup_pi.sh roda no Raspberry Pi quando for fazer o deploy.
#
# O que faz:
#   1. Verifica Python 3.11+
#   2. Cria virtualenv
#   3. Instala dependências Python
#   4. Copia .env.example → .env se não existir
# ─────────────────────────────────────────────────────────────────────────────

$ErrorActionPreference = "Stop"
$JarvisDir = Split-Path -Parent $PSScriptRoot

Write-Host ""
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Cyan
Write-Host "  JARVIS — Windows Dev Setup" -ForegroundColor Cyan
Write-Host "  Dir: $JarvisDir" -ForegroundColor Cyan
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Cyan

# ── 1. Check Python ───────────────────────────────────────────────────────────
Write-Host ""
Write-Host "[1/3] Checking Python version..." -ForegroundColor Yellow

$pythonCmd = $null
foreach ($cmd in @("python", "python3", "py")) {
    try {
        $ver = & $cmd --version 2>&1
        if ($ver -match "Python (\d+)\.(\d+)") {
            $major = [int]$Matches[1]
            $minor = [int]$Matches[2]
            if ($major -ge 3 -and $minor -ge 11) {
                $pythonCmd = $cmd
                Write-Host "  Found: $ver" -ForegroundColor Green
                break
            } else {
                Write-Host "  Found $ver but need 3.11+. Trying next..." -ForegroundColor DarkYellow
            }
        }
    } catch { }
}

if (-not $pythonCmd) {
    Write-Host "  ERROR: Python 3.11+ not found." -ForegroundColor Red
    Write-Host "  Download: https://www.python.org/downloads/" -ForegroundColor Red
    exit 1
}

# ── 2. Create virtualenv ──────────────────────────────────────────────────────
Write-Host ""
Write-Host "[2/3] Setting up virtual environment..." -ForegroundColor Yellow

$venvPath = Join-Path $JarvisDir "venv"

if (-not (Test-Path $venvPath)) {
    & $pythonCmd -m venv $venvPath
    Write-Host "  Virtualenv created at: $venvPath" -ForegroundColor Green
} else {
    Write-Host "  Virtualenv already exists — skipping." -ForegroundColor DarkYellow
}

$pipExe  = Join-Path $venvPath "Scripts\pip.exe"
$pythonExe = Join-Path $venvPath "Scripts\python.exe"

# ── 3. Install dependencies ───────────────────────────────────────────────────
Write-Host ""
Write-Host "[3/3] Installing Python dependencies..." -ForegroundColor Yellow

& $pipExe install --upgrade pip -q
& $pipExe install -r (Join-Path $JarvisDir "requirements.txt")

Write-Host "  Dependencies installed." -ForegroundColor Green

# ── .env ──────────────────────────────────────────────────────────────────────
$envFile    = Join-Path $JarvisDir ".env"
$envExample = Join-Path $JarvisDir ".env.example"

if (-not (Test-Path $envFile)) {
    Copy-Item $envExample $envFile
    Write-Host ""
    Write-Host "  Created .env — adicione seu NIM_API_KEY antes de rodar." -ForegroundColor DarkYellow
}

# ── Summary ───────────────────────────────────────────────────────────────────
Write-Host ""
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Cyan
Write-Host "  Setup Windows concluido!" -ForegroundColor Green
Write-Host ""
Write-Host "  Proximos passos:" -ForegroundColor White
Write-Host "  1. Edite .env e coloque seu NIM_API_KEY" -ForegroundColor White
Write-Host "  2. Ative o venv:" -ForegroundColor White
Write-Host "     .\venv\Scripts\Activate.ps1" -ForegroundColor DarkCyan
Write-Host "  3. Teste o LLM no Windows:" -ForegroundColor White
Write-Host "     python scripts\test_llm.py" -ForegroundColor DarkCyan
Write-Host "  4. Quando for para o Pi, rode:" -ForegroundColor White
Write-Host "     bash scripts/setup_pi.sh" -ForegroundColor DarkCyan
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Cyan

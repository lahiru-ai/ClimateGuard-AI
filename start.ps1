<#
.SYNOPSIS
    One-command / one-click launcher for ClimateGuard AI (Backend + Frontend + optional Ollama).
.DESCRIPTION
    Starts the FastAPI backend (port 8000), Next.js frontend (port 3000), and Ollama (port 11434, if installed),
    waits for health checks, opens http://127.0.0.1:3000 in the default browser, and cleanly stops
    spawned processes on Ctrl+C.
.PARAMETER NoBrowser
    Do not automatically open the browser after startup.
#>
param(
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RootDir

$LogDir = Join-Path $env:TEMP "climateguard-ai-logs"
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}

function Test-PortOpen {
    param([int]$Port, [string]$TargetHost = "127.0.0.1")
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $async = $client.BeginConnect($TargetHost, $Port, $null, $null)
        $wait = $async.AsyncWaitHandle.WaitOne(300, $false)
        if ($wait -and $client.Connected) {
            $client.EndConnect($async)
            return $true
        }
        return $false
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

function Find-PythonWithUvicorn {
    $candidates = @(
        (Join-Path $RootDir ".venv\Scripts\python.exe"),
        (Join-Path $RootDir ".venv-gis\Scripts\python.exe"),
        "python"
    )
    foreach ($cand in $candidates) {
        if ($cand -ne "python" -and -not (Test-Path $cand)) {
            continue
        }
        try {
            $null = & $cand -c "import uvicorn, fastapi" 2>$null
            if ($LASTEXITCODE -eq 0) {
                return $cand
            }
        } catch {
            continue
        }
    }
    return $null
}

function Stop-ProcessTree {
    param([int]$ProcessId)
    if ($ProcessId -gt 0) {
        & taskkill /PID $ProcessId /T /F 2>$null | Out-Null
    }
}

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "   ClimateGuard AI - One-Click Launcher   " -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

# 1. Verify Python + uvicorn/fastapi
$PythonExe = Find-PythonWithUvicorn
if (-not $PythonExe) {
    Write-Host "[ERROR] Could not find a Python environment with 'uvicorn' and 'fastapi' installed." -ForegroundColor Red
    Write-Host "        Run: pip install -r backend/requirements.txt" -ForegroundColor Yellow
    exit 1
}
Write-Host "[OK] Python: $PythonExe" -ForegroundColor Green

# 2. Verify npm
$NpmCmd = Get-Command npm.cmd -ErrorAction SilentlyContinue
if (-not $NpmCmd) {
    Write-Host "[ERROR] 'npm.cmd' not found. Please install Node.js 18+." -ForegroundColor Red
    exit 1
}

# 3. Ensure frontend/.env.local and node_modules exist
$FrontendDir = Join-Path $RootDir "frontend"
$FrontendEnvLocal = Join-Path $FrontendDir ".env.local"
$FrontendEnvExample = Join-Path $FrontendDir ".env.example"
if (-not (Test-Path $FrontendEnvLocal) -and (Test-Path $FrontendEnvExample)) {
    Copy-Item $FrontendEnvExample $FrontendEnvLocal
    Write-Host "[OK] Created frontend/.env.local from .env.example" -ForegroundColor Green
}

$NodeModulesDir = Join-Path $FrontendDir "node_modules"
if (-not (Test-Path $NodeModulesDir)) {
    Write-Host "[SETUP] Installing frontend dependencies (npm install)..." -ForegroundColor Yellow
    Push-Location $FrontendDir
    try {
        & npm.cmd install
        if ($LASTEXITCODE -ne 0) {
            throw "npm install failed with exit code $LASTEXITCODE"
        }
    } finally {
        Pop-Location
    }
}

$StartedProcesses = @()

try {
    # 4. Optional Ollama
    $OllamaCmd = Get-Command ollama -ErrorAction SilentlyContinue
    if ($OllamaCmd) {
        if (Test-PortOpen -Port 11434) {
            Write-Host "[OK] Ollama already running on port 11434" -ForegroundColor Green
        } else {
            Write-Host "[START] Starting Ollama server..." -ForegroundColor Cyan
            $ollamaProc = Start-Process -FilePath $OllamaCmd.Source `
                -ArgumentList @("serve") `
                -RedirectStandardOutput (Join-Path $LogDir "ollama.out.log") `
                -RedirectStandardError (Join-Path $LogDir "ollama.err.log") `
                -WindowStyle Hidden -PassThru
            $StartedProcesses += @{ Name = "Ollama"; Proc = $ollamaProc }
        }
    } else {
        Write-Host "[INFO] Ollama not installed; AI assistant will use grounded FAQ fallback." -ForegroundColor DarkGray
    }

    # 5. Start FastAPI Backend (port 8000)
    $BackendProc = $null
    if (Test-PortOpen -Port 8000) {
        Write-Host "[OK] Backend already running on http://127.0.0.1:8000" -ForegroundColor Green
    } else {
        Write-Host "[START] Starting FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
        $BackendProc = Start-Process -FilePath $PythonExe `
            -ArgumentList @("-m", "uvicorn", "backend.src.api.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload", "--reload-dir", "backend/src") `
            -WorkingDirectory $RootDir `
            -RedirectStandardOutput (Join-Path $LogDir "backend.out.log") `
            -RedirectStandardError (Join-Path $LogDir "backend.err.log") `
            -WindowStyle Hidden -PassThru
        $StartedProcesses += @{ Name = "Backend"; Proc = $BackendProc }
    }

    # 6. Start Next.js Frontend (port 3000)
    $FrontendProc = $null
    if (Test-PortOpen -Port 3000) {
        Write-Host "[OK] Frontend already running on http://127.0.0.1:3000" -ForegroundColor Green
    } else {
        Write-Host "[START] Starting Next.js frontend on http://127.0.0.1:3000 ..." -ForegroundColor Cyan
        $FrontendProc = Start-Process -FilePath $NpmCmd.Source `
            -ArgumentList @("run", "dev") `
            -WorkingDirectory $FrontendDir `
            -RedirectStandardOutput (Join-Path $LogDir "frontend.out.log") `
            -RedirectStandardError (Join-Path $LogDir "frontend.err.log") `
            -WindowStyle Hidden -PassThru
        $StartedProcesses += @{ Name = "Frontend"; Proc = $FrontendProc }
    }

    # 7. Wait for Backend and Frontend readiness
    Write-Host "[WAIT] Waiting for services to become ready..." -ForegroundColor Yellow
    $timeoutSeconds = 60
    $elapsed = 0
    $backendReady = $false
    $frontendReady = $false

    while ($elapsed -lt $timeoutSeconds) {
        if ($BackendProc -and $BackendProc.HasExited) {
            Write-Host "[ERROR] Backend exited unexpectedly (code $($BackendProc.ExitCode))." -ForegroundColor Red
            $errLog = Join-Path $LogDir "backend.err.log"
            if (Test-Path $errLog) { Get-Content $errLog -Tail 20 }
            exit 1
        }
        if ($FrontendProc -and $FrontendProc.HasExited) {
            Write-Host "[ERROR] Frontend exited unexpectedly (code $($FrontendProc.ExitCode))." -ForegroundColor Red
            $errLog = Join-Path $LogDir "frontend.err.log"
            if (Test-Path $errLog) { Get-Content $errLog -Tail 20 }
            exit 1
        }

        if (-not $backendReady) {
            try {
                $resp = Invoke-WebRequest -Uri "http://127.0.0.1:8000/api/v1/health" -UseBasicParsing -TimeoutSec 2
                if ($resp.StatusCode -eq 200) { $backendReady = $true }
            } catch {}
        }

        if (-not $frontendReady) {
            if (Test-PortOpen -Port 3000) {
                try {
                    $fResp = Invoke-WebRequest -Uri "http://127.0.0.1:3000" -UseBasicParsing -TimeoutSec 2
                    if ($fResp.StatusCode -ge 200 -and $fResp.StatusCode -lt 500) { $frontendReady = $true }
                } catch {}
            }
        }

        if ($backendReady -and $frontendReady) {
            break
        }

        Start-Sleep -Seconds 1
        $elapsed++
    }

    if (-not ($backendReady -and $frontendReady)) {
        Write-Host "[ERROR] Timed out waiting for services (backend=$backendReady, frontend=$frontendReady)." -ForegroundColor Red
        Write-Host "        Check logs in: $LogDir" -ForegroundColor Yellow
        exit 1
    }

    Write-Host ""
    Write-Host "==========================================" -ForegroundColor Green
    Write-Host "   ClimateGuard AI is LIVE!               " -ForegroundColor Green
    Write-Host "==========================================" -ForegroundColor Green
    Write-Host "  Frontend : http://127.0.0.1:3000"
    Write-Host "  API Docs : http://127.0.0.1:8000/docs"
    Write-Host "  Logs     : $LogDir"
    Write-Host ""

    if (-not $NoBrowser) {
        Start-Process "http://127.0.0.1:3000"
    }

    if ($StartedProcesses.Count -gt 0) {
        Write-Host "Press Ctrl+C to stop all services started by this launcher..." -ForegroundColor Yellow
        while ($true) {
            Start-Sleep -Seconds 1
        }
    } else {
        Write-Host "All services were already running." -ForegroundColor Cyan
    }
} finally {
    if ($StartedProcesses.Count -gt 0) {
        Write-Host ""
        Write-Host "[STOP] Shutting down launched services..." -ForegroundColor Yellow
        foreach ($entry in $StartedProcesses) {
            if ($entry.Proc -and -not $entry.Proc.HasExited) {
                Write-Host "  Stopping $($entry.Name) (PID $($entry.Proc.Id))..."
                Stop-ProcessTree -ProcessId $entry.Proc.Id
            }
        }
        Write-Host "[OK] All launched services stopped." -ForegroundColor Green
    }
}

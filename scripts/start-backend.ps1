<#
.SYNOPSIS
    Reliable Windows PowerShell launcher for the ClimateGuard AI FastAPI backend.
.DESCRIPTION
    1. Changes to the project root directory.
    2. Checks whether port 8000 (or -Port) is occupied.
    3. Identifies the process holding the port, including orphaned uvicorn --reload child workers.
    4. Never silently kills unrelated processes.
    5. Starts uvicorn reliably (scoped --reload-dir backend/src, or -NoReload).
    6. Waits for GET /api/v1/health to return HTTP 200.
    7. Displays diagnostic logs and errors if startup fails.
.PARAMETER Port
    TCP port to bind (default: 8000).
.PARAMETER NoReload
    Disable uvicorn --reload (recommended for long-running stability on Windows).
.PARAMETER Restart
    If a ClimateGuard AI uvicorn process is already holding the port, stop its process tree first.
    Never kills unrelated processes.
.PARAMETER Background
    Leave the backend running in the background after health check passes (do not wait/attach).
#>
param(
    [int]$Port = 8000,
    [switch]$NoReload,
    [switch]$Restart,
    [switch]$Background
)

$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $RootDir

$LogDir = Join-Path $env:TEMP "climateguard-ai-logs"
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}
$OutLog = Join-Path $LogDir "backend.out.log"
$ErrLog = Join-Path $LogDir "backend.err.log"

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
            $resolved = & $cand -c "import sys, uvicorn, fastapi; print(sys.executable)" 2>$null
            if ($LASTEXITCODE -eq 0 -and $resolved) {
                return ($resolved | Select-Object -First 1).Trim()
            }
        } catch {
            continue
        }
    }
    return $null
}

function Get-PortOccupants {
    param([int]$TargetPort)
    $conns = Get-NetTCPConnection -LocalPort $TargetPort -State Listen -ErrorAction SilentlyContinue
    if (-not $conns) {
        return @()
    }
    $results = @()
    foreach ($c in $conns) {
        $ownerPid = [int]$c.OwningProcess
        $proc = Get-CimInstance Win32_Process -Filter "ProcessId = $ownerPid" -ErrorAction SilentlyContinue
        if ($proc) {
            $isClimateGuard = ($proc.CommandLine -match "backend\.src\.api\.main:app") -or
                              ($proc.CommandLine -match "uvicorn" -and $proc.CommandLine -match "$TargetPort")
            $results += [pscustomobject]@{
                Pid = $ownerPid
                Name = $proc.Name
                CommandLine = $proc.CommandLine
                IsOrphaned = $false
                IsClimateGuard = [bool]$isClimateGuard
            }
        } else {
            # On Windows, an exited uvicorn --reload parent leaves its multiprocessing-fork child
            # holding the inherited socket handle while Get-NetTCPConnection still reports the dead parent PID.
            $orphans = Get-CimInstance Win32_Process -Filter "ParentProcessId = $ownerPid" -ErrorAction SilentlyContinue |
                Where-Object { $_.Name -ne "conhost.exe" }
            if ($orphans) {
                foreach ($o in $orphans) {
                    $isCg = ($o.CommandLine -match "multiprocessing\.spawn") -or ($o.CommandLine -match "backend\.src\.api\.main:app")
                    $results += [pscustomobject]@{
                        Pid = [int]$o.ProcessId
                        Name = $o.Name
                        CommandLine = $o.CommandLine
                        IsOrphaned = $true
                        DeadParentPid = $ownerPid
                        IsClimateGuard = [bool]$isCg
                    }
                }
            } else {
                $results += [pscustomobject]@{
                    Pid = $ownerPid
                    Name = "<exited/unknown>"
                    CommandLine = "<socket held by dead PID $ownerPid>"
                    IsOrphaned = $true
                    IsClimateGuard = $false
                }
            }
        }
    }
    return $results
}

function Stop-ProcessTree {
    param([int]$TargetPid)
    if ($TargetPid -gt 0) {
        & taskkill /PID $TargetPid /T /F 2>$null | Out-Null
    }
}

Write-Host ""
Write-Host "==============================================" -ForegroundColor Cyan
Write-Host "   ClimateGuard AI - Backend Startup Script   " -ForegroundColor Cyan
Write-Host "==============================================" -ForegroundColor Cyan
Write-Host "Working directory: $RootDir"

$PythonExe = Find-PythonWithUvicorn
if (-not $PythonExe) {
    Write-Host "[ERROR] No Python environment with 'uvicorn' and 'fastapi' found." -ForegroundColor Red
    Write-Host "        Install dependencies: pip install -r backend/requirements.txt" -ForegroundColor Yellow
    exit 1
}
Write-Host "[OK] Python interpreter: $PythonExe" -ForegroundColor Green

# Check port availability
$occupants = @(Get-PortOccupants -TargetPort $Port)
if ($occupants.Count -gt 0) {
    Write-Host "[WARN] Port $Port is already in use:" -ForegroundColor Yellow
    foreach ($occ in $occupants) {
        $tag = if ($occ.IsOrphaned) { "ORPHANED" } else { "ACTIVE" }
        Write-Host ("       - PID {0} ({1}) [{2}]: {3}" -f $occ.Pid, $occ.Name, $tag, $occ.CommandLine) -ForegroundColor Yellow
    }

    $nonClimateGuard = $occupants | Where-Object { -not $_.IsClimateGuard }
    if ($nonClimateGuard) {
        Write-Host "[ERROR] Port $Port is occupied by an unrelated process. Refusing to kill it automatically." -ForegroundColor Red
        Write-Host "        Stop that process manually or choose another port with -Port." -ForegroundColor Yellow
        exit 1
    }

    if (-not $Restart) {
        Write-Host "[ERROR] Port $Port is already held by a ClimateGuard backend process." -ForegroundColor Red
        Write-Host "        Re-run with -Restart to cleanly stop it and start a fresh instance." -ForegroundColor Yellow
        exit 1
    }

    foreach ($occ in $occupants) {
        Write-Host "[STOP] Stopping existing ClimateGuard backend process tree (PID $($occ.Pid))..." -ForegroundColor Yellow
        Stop-ProcessTree -TargetPid $occ.Pid
    }
    Start-Sleep -Milliseconds 700
    $remaining = @(Get-PortOccupants -TargetPort $Port)
    if ($remaining.Count -gt 0) {
        Write-Host "[ERROR] Port $Port is still occupied after stopping process(es)." -ForegroundColor Red
        exit 1
    }
}

$uvicornArgs = @(
    "-m", "uvicorn",
    "backend.src.api.main:app",
    "--host", "127.0.0.1",
    "--port", "$Port"
)
if (-not $NoReload) {
    $uvicornArgs += @("--reload", "--reload-dir", "backend/src")
}

Write-Host "[START] Launching Uvicorn: $PythonExe $($uvicornArgs -join ' ')" -ForegroundColor Cyan
Write-Host "        Logs: $OutLog | $ErrLog" -ForegroundColor DarkGray

$proc = $null
$launchedPid = 0
if ($Background) {
    # Use Win32_Process.Create so the background server is detached from the caller's terminal/Job Object
    # and survives if the launching terminal session closes.
    $quotedArgs = ($uvicornArgs | ForEach-Object { if ($_ -match '\s') { "`"$_`"" } else { $_ } }) -join ' '
    $cmdLine = "cmd.exe /c `"`"$PythonExe`" $quotedArgs > `"$OutLog`" 2> `"$ErrLog`"`""
    $startupInfo = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }
    $createRes = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
        CommandLine = $cmdLine
        CurrentDirectory = $RootDir
        ProcessStartupInformation = $startupInfo
    }
    if ($createRes.ReturnValue -ne 0 -or -not $createRes.ProcessId) {
        Write-Host "[ERROR] Failed to launch detached backend process (Win32_Process.Create code $($createRes.ReturnValue))." -ForegroundColor Red
        exit 1
    }
    # Wait briefly for cmd.exe to spawn python.exe
    Start-Sleep -Milliseconds 400
    $childPy = Get-CimInstance Win32_Process -Filter "ParentProcessId = $($createRes.ProcessId) AND Name = 'python.exe'" -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($childPy) {
        $launchedPid = [int]$childPy.ProcessId
        $proc = Get-Process -Id $launchedPid -ErrorAction SilentlyContinue
    } else {
        $launchedPid = [int]$createRes.ProcessId
        $proc = Get-Process -Id $launchedPid -ErrorAction SilentlyContinue
    }
} else {
    $proc = Start-Process -FilePath $PythonExe `
        -ArgumentList $uvicornArgs `
        -WorkingDirectory $RootDir `
        -RedirectStandardOutput $OutLog `
        -RedirectStandardError $ErrLog `
        -WindowStyle Hidden `
        -PassThru
    $launchedPid = $proc.Id
}

$healthUrl = "http://127.0.0.1:$Port/api/v1/health"
$timeoutSeconds = 30
$elapsed = 0
$ready = $false

while ($elapsed -lt $timeoutSeconds) {
    if ($proc -and $proc.HasExited) {
        Write-Host "[ERROR] Uvicorn exited unexpectedly during startup (exit code $($proc.ExitCode))." -ForegroundColor Red
        if (Test-Path $ErrLog) {
            Write-Host "--- stderr (tail 25) ---" -ForegroundColor Yellow
            Get-Content $ErrLog -Tail 25
        }
        if (Test-Path $OutLog) {
            Write-Host "--- stdout (tail 25) ---" -ForegroundColor Yellow
            Get-Content $OutLog -Tail 25
        }
        exit 1
    }

    try {
        $resp = Invoke-WebRequest -Uri $healthUrl -UseBasicParsing -TimeoutSec 2
        if ($resp.StatusCode -eq 200) {
            $ready = $true
            break
        }
    } catch {
        # Still starting up
    }

    Start-Sleep -Milliseconds 500
    $elapsed += 0.5
}

if (-not $ready) {
    Write-Host "[ERROR] Backend did not return HTTP 200 on $healthUrl within ${timeoutSeconds}s." -ForegroundColor Red
    Stop-ProcessTree -TargetPid $launchedPid
    if (Test-Path $ErrLog) { Get-Content $ErrLog -Tail 25 }
    if (Test-Path $OutLog) { Get-Content $OutLog -Tail 25 }
    exit 1
}

Write-Host "[OK] Backend is healthy at $healthUrl (PID $launchedPid)" -ForegroundColor Green
Write-Host "     API Docs: http://127.0.0.1:$Port/docs" -ForegroundColor Green

if ($Background) {
    Write-Host "[INFO] Running in detached background mode. Use -Restart to replace or taskkill /PID $launchedPid /T /F to stop." -ForegroundColor Cyan
    exit 0
}

Write-Host "Press Ctrl+C to stop the backend..." -ForegroundColor Yellow
try {
    while (-not $proc.HasExited) {
        Start-Sleep -Seconds 1
    }
    Write-Host "[WARN] Backend process (PID $($proc.Id)) exited with code $($proc.ExitCode)." -ForegroundColor Yellow
} finally {
    if ($proc -and -not $proc.HasExited) {
        Write-Host "[STOP] Stopping backend (PID $($proc.Id))..." -ForegroundColor Yellow
        Stop-ProcessTree -TargetPid $proc.Id
    }
}

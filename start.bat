@echo off
title ClimateGuard AI Launcher
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" %*
if errorlevel 1 (
    echo.
    echo Launcher exited with an error.
    pause
)

@echo off
title MPV Curve Editor
cd /d "%~dp0"

if not exist "..\python.exe" (
    echo ERROR: python.exe not found!
    echo Place curve_editor folder under mpv-lazy directory.
    pause
    exit /b
)

:: Open browser, then start Python server in this window
start http://127.0.0.1:18920/
"..\python.exe" "%~dp0mpv-curve-editor.py"

echo Server stopped.
pause
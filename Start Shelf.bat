@echo off
cd /d "%~dp0"
python -c "import webview" 2>nul || python -m pip install pywebview
if errorlevel 1 (pause & exit /b)
start "" pythonw launcher.py

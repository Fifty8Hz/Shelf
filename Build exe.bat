@echo off
cd /d "%~dp0"
python -m pip install pywebview pyinstaller
if errorlevel 1 (pause & exit /b)
python -m PyInstaller --noconfirm --onefile --windowed --name Shelf --icon shelf.ico --add-data "ui.html;." launcher.py
if errorlevel 1 (pause & exit /b)
echo Done. Shelf.exe is in the dist folder.
pause

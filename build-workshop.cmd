@echo off
setlocal
cd /d "%~dp0"
python -m PyInstaller --noconfirm --onedir --windowed --name SenkoWorkshop --add-data "build.json;." --exclude-module PyQt5 --exclude-module PyQt6 --exclude-module PySide6.QtQuick --exclude-module PySide6.QtQml --exclude-module PySide6.QtWebEngineCore main.py
exit /b %errorlevel%

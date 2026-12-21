@echo off
cd /d "%~dp0"
if not exist ".local\env\Scripts\python.exe" (
  echo Please follow docs\localhost.md first.
  pause
  exit /b 1
)
".local\env\Scripts\python.exe" launch.py
if errorlevel 1 pause

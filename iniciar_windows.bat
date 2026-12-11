@echo off
cd /d "%~dp0"
py -3 main.py --portable %*
if errorlevel 1 pause

@echo off
cd /d "%~dp0.."
py -3 -c "import os; from comtypes.client import GetModule; GetModule(os.path.join(os.environ['SystemRoot'],'System32','UIAutomationCore.dll'))"
if errorlevel 1 exit /b 1
py -3 -m PyInstaller --noconfirm --clean --onedir --windowed --name Lexora --collect-submodules pystray --hidden-import PIL._tkinter_finder --hidden-import comtypes.gen.UIAutomationClient main.py
if errorlevel 1 exit /b 1
copy README.md dist\Lexora\README.md
copy QA.md dist\Lexora\QA.md
copy CHANGELOG.md dist\Lexora\CHANGELOG.md
copy scripts\portable_windows.bat dist\Lexora\Iniciar-Lexora.bat

@echo off
cd /d "%~dp0.."
py -3 -m PyInstaller --noconfirm --clean --onedir --windowed --name Lexora --collect-submodules pystray --hidden-import PIL._tkinter_finder main.py

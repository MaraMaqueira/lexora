#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python3 -m PyInstaller --noconfirm --clean --onedir --windowed --name Lexora --collect-submodules pystray --hidden-import PIL._tkinter_finder main.py

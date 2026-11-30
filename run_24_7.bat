@echo off
cd /d "%~dp0"
py -m pip install -r requirements.txt
py check_offsets.py --loop 15 %*
pause

@echo off
cd /d "%~dp0"
python check_config.py --send-test
pause

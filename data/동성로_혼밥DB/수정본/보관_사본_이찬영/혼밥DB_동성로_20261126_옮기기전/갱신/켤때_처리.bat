@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -B -I -u 켤때_처리.py
if errorlevel 9009 py -B -I -u 켤때_처리.py

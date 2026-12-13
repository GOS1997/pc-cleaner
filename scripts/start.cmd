@echo off
rem Double-click to open PC Cleaner.
cd /d "%~dp0.."
start "" "%LOCALAPPDATA%\Python\pythoncore-3.14-64\pythonw.exe" -m pc_cleaner

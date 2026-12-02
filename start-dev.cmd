@echo off
start "Mini Mart Backend" /D "%~dp0backend" "%~dp0backend\venv\Scripts\python.exe" run.py
start "Mini Mart Frontend" /D "%~dp0frontend" cmd.exe /k "npm.cmd run dev"

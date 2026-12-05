@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto :ambiente_ok
echo Ambiente ainda nao instalado. Rodando instalar_windows.bat primeiro...
call "%~dp0instalar_windows.bat"
if not exist ".venv\Scripts\python.exe" exit /b 1
:ambiente_ok
start "" ".venv\Scripts\pythonw.exe" main.py

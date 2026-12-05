@echo off
setlocal
REM Cria o ambiente virtual (.venv) e instala as dependencias. Rodar uma vez.
chcp 65001 >nul
cd /d "%~dp0"
set "LOG=%~dp0instalar_log.txt"
echo Pasta do projeto: %CD%
echo.

REM 1) O projeto precisa estar descompactado (nao rode de dentro do .zip)
if not exist "%~dp0requirements.txt" goto :erro_zip
if not exist "%~dp0main.py" goto :erro_zip

REM 2) Procura o Python 3.10
set "PY="
py -3.10 --version >nul 2>&1 && set "PY=py -3.10"
if not defined PY if exist "%LocalAppData%\Programs\Python\Python310\python.exe" set "PY="%LocalAppData%\Programs\Python\Python310\python.exe""
if not defined PY if exist "%ProgramFiles%\Python310\python.exe" set "PY="%ProgramFiles%\Python310\python.exe""
if defined PY goto :python_ok
python --version 2>nul | findstr /b /c:"Python 3.10." >nul && set "PY=python"
:python_ok
if not defined PY goto :erro_python
echo [1/3] Python encontrado:
%PY% --version

REM 3) Cria o ambiente virtual
echo [2/3] Preparando o ambiente virtual .venv ...
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
if not exist ".venv\Scripts\python.exe" goto :erro_venv

REM 4) Instala as dependencias (saida completa em instalar_log.txt)
echo [3/3] Instalando dependencias. Pode levar alguns minutos...
".venv\Scripts\python.exe" -m pip install --upgrade pip > "%LOG%" 2>&1
".venv\Scripts\python.exe" -m pip install -r requirements.txt >> "%LOG%" 2>&1
if errorlevel 1 goto :erro_pip
".venv\Scripts\python.exe" -c "import basic_pitch, PySide6, music21; print('Dependencias OK')" >> "%LOG%" 2>&1
if errorlevel 1 goto :erro_pip

where ffmpeg >nul 2>&1 || echo [AVISO] FFmpeg nao encontrado. Instale com: winget install Gyan.FFmpeg  e abra um novo terminal.
echo.
echo ================================================================
echo  Instalacao concluida!
echo  Abrir o app:      executar_windows.bat
echo  Gerar o .exe:     gerar_exe_windows.bat
echo ================================================================
pause
exit /b 0

:erro_zip
echo [ERRO] Nao achei os arquivos do projeto nesta pasta: %CD%
echo Isso acontece quando o .bat e aberto de dentro do .zip.
echo Clique com o botao direito no gerador-cifras.zip, escolha "Extrair Tudo..."
echo e rode o instalar_windows.bat dentro da pasta extraida.
pause
exit /b 1

:erro_python
echo [ERRO] Python 3.10 nao encontrado.
echo Instale com o comando abaixo no PowerShell, FECHE e abra a janela de novo
echo e rode este arquivo outra vez:
echo     winget install Python.Python.3.10
echo.
echo Pythons encontrados neste PC:
py --list 2>nul || where python 2>nul || echo     nenhum
pause
exit /b 1

:erro_venv
echo [ERRO] Nao foi possivel criar a pasta .venv em %CD%
echo Verifique se a pasta nao esta protegida (ex: dentro de Arquivos de Programas
echo ou sincronizada pelo OneDrive). Tente mover o projeto para C:\gerador-cifras
pause
exit /b 1

:erro_pip
echo [ERRO] Falha ao instalar as dependencias. Ultimas linhas do log:
echo ----------------------------------------------------------------
powershell -NoProfile -Command "Get-Content -Tail 25 '%LOG%'"
echo ----------------------------------------------------------------
echo Log completo: %LOG%
pause
exit /b 1

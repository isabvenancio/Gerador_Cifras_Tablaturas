@echo off
setlocal
REM Gera dist\GeradorCifras\GeradorCifras.exe (pasta portatil, pode ser zipada).
chcp 65001 >nul
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto :ambiente_ok
echo Ambiente ainda nao instalado. Rodando instalar_windows.bat primeiro...
call "%~dp0instalar_windows.bat"
if not exist ".venv\Scripts\python.exe" exit /b 1
:ambiente_ok
set "VPY=%~dp0.venv\Scripts\python.exe"

echo [1/3] Instalando o PyInstaller...
"%VPY%" -m pip install --quiet "pyinstaller>=6.6"
if errorlevel 1 goto :erro_pyinstaller

echo [2/3] Gerando o executavel. Pode levar alguns minutos...
"%VPY%" -m PyInstaller --noconfirm --clean GeradorCifras.spec > "%~dp0gerar_exe_log.txt" 2>&1
if not errorlevel 1 goto :build_ok
echo [ERRO] PyInstaller falhou. Ultimas linhas de gerar_exe_log.txt:
powershell -NoProfile -Command "Get-Content -Tail 25 'gerar_exe_log.txt'"
pause
exit /b 1
:build_ok

echo [3/3] Copiando o FFmpeg e compactando...
set "FF="
for /f "delims=" %%F in ('where ffmpeg 2^>nul') do if not defined FF set "FF=%%F"
if not defined FF goto :sem_ffmpeg
copy /y "%FF%" "dist\GeradorCifras\" >nul
echo FFmpeg incluido: %FF%
goto :ffmpeg_ok
:sem_ffmpeg
echo [AVISO] ffmpeg.exe nao encontrado: o app vai exigir o FFmpeg instalado no PC.
:ffmpeg_ok
powershell -NoProfile -Command "Compress-Archive -Force -Path 'dist\GeradorCifras' -DestinationPath 'dist\GeradorCifras-windows.zip'"
echo.
echo Pronto: dist\GeradorCifras\GeradorCifras.exe
echo Pacote para enviar: dist\GeradorCifras-windows.zip
explorer "dist\GeradorCifras"
pause
exit /b 0

:erro_pyinstaller
echo [ERRO] Falha ao instalar o PyInstaller. Verifique a internet.
pause
exit /b 1

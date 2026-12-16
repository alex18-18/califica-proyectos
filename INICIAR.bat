@echo off
chcp 65001 >nul
title Califica - votacion en vivo
cd /d "%~dp0src"
where python >nul 2>nul
if errorlevel 1 (
  echo.
  echo  No se encontro Python. Instalalo desde https://www.python.org/downloads/
  echo  y marca la casilla "Add Python to PATH".
  pause
  exit /b
)
rem abre el panel 2 segundos despues, cuando el servidor ya esta listo
start "" /min cmd /c "timeout /t 2 >nul & start http://localhost:8000/admin"
python servidor.py
pause

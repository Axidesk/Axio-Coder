@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Axio Coder

echo.
echo   Axio Coder
echo   ----------------------------------------
echo.

where node >nul 2>nul
if errorlevel 1 (
  echo   Node.js nao encontrado.
  echo   Com winget:  winget install --id OpenJS.NodeJS.LTS -e --source winget
  echo   Sem winget:  siga o bloco "Sem winget" do README ^(Sandbox/Server/LTSC^)
  echo   Depois feche e reabra esta janela.
  echo.
  pause
  exit /b 1
)

set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
  where python >nul 2>nul
  if errorlevel 1 (
    echo   Python nao encontrado.
    echo   Com winget:  winget install --id Python.Python.3.12 -e --source winget
    echo   Sem winget:  siga o bloco "Sem winget" do README ^(Sandbox/Server/LTSC^)
    echo   Depois feche e reabra esta janela.
    echo.
    pause
    exit /b 1
  )
  echo   [1/4] Criando o ambiente Python...
  python -m venv .venv
  if errorlevel 1 goto :erro
)

if not exist "%PY%" goto :erro

if not exist ".venv\.dependencias-prontas" (
  echo   [2/4] Instalando as dependencias Python...
  echo         A primeira vez demora alguns minutos.
  "%PY%" -m pip install --upgrade pip --quiet
  "%PY%" -m pip install -r requirements.txt
  if errorlevel 1 goto :erro
  echo ok> ".venv\.dependencias-prontas"
)

if not exist "node_modules" (
  echo   [3/4] Instalando as dependencias Node...
  call npm install
  if errorlevel 1 goto :erro
)

if not exist "src\frontend\vendor\viewer\dist\web-ifc.wasm" (
  echo   [4/4] Compilando o visualizador de formatos...
  call npm run build:viewer
  if errorlevel 1 goto :erro
)

echo.
echo   A arrancar...
echo.
call npm start
exit /b 0

:erro
echo.
echo   Nao foi possivel preparar o ambiente.
echo   Veja a mensagem de erro acima.
echo.
pause
exit /b 1

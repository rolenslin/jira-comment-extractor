@echo off
REM ==========================================================
REM  Jira Spreadsheet Integrator - one-click start (Windows)
REM  Double-click this file. It serves this folder on
REM  http://localhost:8000 and opens the tool in your browser.
REM  Google sign-in only works from http://, not file://.
REM  Keep this window open while you use the tool.
REM ==========================================================
cd /d "%~dp0"

REM ---- If your company requires a proxy, remove REM and set the address ----
REM set HTTPS_PROXY=http://proxy.company.com:8080

set PORT=8000
set PAGE=index.html
set BRIDGE=jira-bridge.py

if not exist "%BRIDGE%" (
  echo Could not find %BRIDGE% in this folder:
  echo   %CD%
  echo Put all three files ^(HTML, jira-bridge.py, this .bat^) in the same folder.
  pause
  exit /b 1
)

if not exist "%PAGE%" (
  echo Could not find %PAGE% in this folder:
  echo   %CD%
  echo Put this .bat file next to the HTML file and try again.
  pause
  exit /b 1
)

set PY=
where py >nul 2>nul && set PY=py -3
if "%PY%"=="" ( where python >nul 2>nul && set PY=python )

if "%PY%"=="" (
  echo Python was not found, so the local server cannot start.
  echo Install Python from https://www.python.org/downloads/ ^(tick "Add to PATH"^),
  echo then double-click this file again.
  pause
  exit /b 1
)

echo Starting the local bridge ^(serves the page and forwards Jira calls^)...
echo Close this window when you are finished.
%PY% "%BRIDGE%"
pause

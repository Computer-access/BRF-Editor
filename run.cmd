@echo off
rem ======================================================================
rem  BRF Editor - RUN : builds once if needed, then starts BRF Editor from the source.
rem  You can drop BRF files or documents onto this file to open them.
rem ======================================================================
setlocal EnableExtensions
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" goto :build
fc /b requirements.txt .venv\requirements.stamp >nul 2>nul
if errorlevel 1 goto :build
if not exist "data\liblouis\version.txt" goto :build
goto :run

:build
set "BRF_NOPAUSE=1"
call "%~dp0build.cmd"
if errorlevel 1 ( pause & exit /b 1 )

:run
start "BRF Editor" ".venv\Scripts\pythonw.exe" "%~dp0BrfEditor.pyw" %*
endlocal

@echo off
rem BRF Editor - CLEAN : removes build results (.venv, build, dist). data\liblouis stays.
cd /d "%~dp0"
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist .venv rmdir /s /q .venv
echo Cleaned. Run build.cmd or run.cmd to build again.
if not "%BRF_NOPAUSE%"=="1" pause

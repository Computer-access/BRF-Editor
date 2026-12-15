@echo off
rem ======================================================================
rem  BRF Editor - TEST : builds (if needed), then runs all tests
rem ======================================================================
rem The full output goes to test_output.txt in this folder; this window shows only the result.
if "%~1"=="__logged" goto :tests
setlocal
set "PYTHONIOENCODING=utf-8"
set "PYTHONUNBUFFERED=1"
set "OUTER_NOPAUSE=%BRF_NOPAUSE%"
set "BRF_NOPAUSE=1"
call "%~f0" __logged > "%~dp0test_output.txt" 2>&1
set "RESULT=%errorlevel%"
echo.
if "%RESULT%"=="0" (echo ===== ALL TESTS PASSED =====) else (echo ===== TESTS FAILED ===== & findstr /b /c:"FAIL:" /c:"ERROR:" "%~dp0test_output.txt")
echo The full output is in test_output.txt.
if not "%OUTER_NOPAUSE%"=="1" pause
endlocal & exit /b %RESULT%

:tests
setlocal EnableExtensions
cd /d "%~dp0"
title BRF Editor - Tests
set "BRF_NOPAUSE_SAVED=%BRF_NOPAUSE%"
set "BRF_NOPAUSE=1"
call "%~dp0build.cmd"
if errorlevel 1 goto :fail

echo.
echo ===== tests =====
".venv\Scripts\python.exe" -m unittest discover -s tests -t . -v
if errorlevel 1 goto :fail

echo.
echo ===== ALL TESTS PASSED =====
set "BRF_NOPAUSE=%BRF_NOPAUSE_SAVED%"
if not "%BRF_NOPAUSE%"=="1" pause
endlocal & exit /b 0

:fail
echo.
echo ===== TESTS FAILED =====
set "BRF_NOPAUSE=%BRF_NOPAUSE_SAVED%"
if not "%BRF_NOPAUSE%"=="1" pause
endlocal & exit /b 1

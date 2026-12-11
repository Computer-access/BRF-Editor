@echo off
rem ======================================================================
rem  BRF Editor - BUILD
rem  1. finds Python 3 (64-bit)
rem  2. creates the .venv virtual environment and installs requirements.txt
rem  3. puts liblouis (braille translator) into data\liblouis:
rem     copied from NVDA when NVDA is installed, otherwise downloaded
rem  Double-click it, or run it from a command prompt. run.cmd calls it when needed.
rem ======================================================================
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
title BRF Editor - Build
echo.
echo ===== BRF Editor : build =====

rem ---------- Python ----------
rem BRF_PYTHON may name python.exe; otherwise the python.exe on PATH, otherwise the py launcher.
set "PY=%BRF_PYTHON%"
if not defined PY for /f "delims=" %%P in ('where python 2^>nul') do (
    if not defined PY echo %%P| findstr /i "WindowsApps" >nul || set "PY=%%P"
)
if not defined PY for %%V in (3.12 3.13 3) do (
    if not defined PY for /f "delims=" %%P in ('py -%%V -c "import sys;print(sys.executable)" 2^>nul') do set "PY=%%P"
)
if not defined PY (
    echo [ERROR] Python 3 was not found. Install the 64-bit Python from https://www.python.org
    echo         and tick "Add python.exe to PATH", then run build.cmd again.
    goto :fail
)
set "PY_BITS="
for /f "delims=" %%B in ('call "!PY!" -c "import struct;print(struct.calcsize('P')*8)"') do set "PY_BITS=%%B"
for /f "delims=" %%V in ('call "!PY!" -c "import sys;print(sys.version.split()[0])"') do set "PY_VER=%%V"
if not defined PY_BITS (
    echo [ERROR] !PY! does not run.
    goto :fail
)
if not "!PY_BITS!"=="64" (
    echo [ERROR] Python !PY_VER! is !PY_BITS!-bit. BRF Editor needs 64-bit Python ^(liblouis is 64-bit^).
    goto :fail
)
echo [ok] Python !PY_VER! 64-bit

if not exist ".venv\Scripts\python.exe" (
    echo [..] creating the virtual environment .venv
    "!PY!" -m venv .venv
    if errorlevel 1 ( echo [ERROR] could not create .venv & goto :fail )
)
fc /b requirements.txt .venv\requirements.stamp >nul 2>nul
if errorlevel 1 (
    echo [..] installing Python packages ^(first time only, needs internet^)
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q --upgrade pip
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
    if errorlevel 1 ( echo [ERROR] pip install failed & goto :fail )
    copy /y requirements.txt .venv\requirements.stamp >nul
)
echo [ok] Python packages ready

rem ---------- liblouis ----------
if not exist "data\liblouis\liblouis.dll" (
    for %%D in ("%ProgramW6432%\NVDA" "%ProgramFiles%\NVDA" "%LOCALAPPDATA%\Programs\NVDA") do (
        if not exist "data\liblouis\liblouis.dll" if exist "%%~D\liblouis.dll" if exist "%%~D\louis\tables" (
            echo [..] copying liblouis from %%~D
            ".venv\Scripts\python.exe" -c "import struct,sys;d=open(sys.argv[1],'rb').read(4096);o=int.from_bytes(d[60:64],'little');sys.exit(0 if d[o+4:o+6]==b'\x64\x86' else 1)" "%%~D\liblouis.dll"
            if errorlevel 1 (
                echo [..] the liblouis of this NVDA is 32-bit; it cannot be used
            ) else (
                xcopy /e /i /q /y "%%~D\louis\tables" "data\liblouis\tables" >nul
                copy /y "%%~D\liblouis.dll" "data\liblouis\" >nul
            )
        )
    )
)
if not exist "data\liblouis\liblouis.dll" (
    powershell -NoProfile -ExecutionPolicy Bypass -File tools\get_liblouis.ps1
)
if exist "data\liblouis\liblouis.dll" (
    echo [ok] liblouis in data\liblouis
) else (
    echo [WARNING] liblouis was not found or downloaded. BRF files still open, but
    echo           translation needs liblouis: install NVDA and run build.cmd again.
)
copy /y installer\liblouis-README.txt data\liblouis\README.txt >nul 2>nul

echo ===== build finished successfully =====
if not "%BRF_NOPAUSE%"=="1" pause
endlocal & exit /b 0

:fail
echo ===== build FAILED =====
if not "%BRF_NOPAUSE%"=="1" pause
endlocal & exit /b 1

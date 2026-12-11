@echo off
rem ======================================================================
rem  BRF Editor - INSTALLER : build, test, make BrfEditor.exe, make the setup
rem  Result: dist\BrfEditor-<version>-setup.exe
rem    installer.cmd          build + all tests + installer
rem    installer.cmd notest   skip the tests (faster)
rem  Needs Inno Setup 6 (https://jrsoftware.org/isinfo.php  or  winget install JRSoftware.InnoSetup).
rem  PyInstaller is installed into .venv automatically when missing.
rem ======================================================================
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"
title BRF Editor - Build installer
set "BRF_NOPAUSE_SAVED=%BRF_NOPAUSE%"
set "BRF_NOPAUSE=1"
set "PY=.venv\Scripts\python.exe"

rem ---------- 1. build and test ----------
if /i "%~1"=="notest" (
    call "%~dp0build.cmd"
) else (
    call "%~dp0test.cmd"
)
if errorlevel 1 ( echo [ERROR] build or tests failed - no installer made. & goto :fail )

echo.
echo ===== BRF Editor : installer =====

rem ---------- 2. Inno Setup ----------
set "ISCC="
for /f "delims=" %%M in ('where iscc 2^>nul') do if not defined ISCC set "ISCC=%%M"
for %%D in ("%ProgramFiles(x86)%\Inno Setup 6" "%ProgramFiles%\Inno Setup 6" "%LOCALAPPDATA%\Programs\Inno Setup 6") do (
    if not defined ISCC if exist "%%~D\ISCC.exe" set "ISCC=%%~D\ISCC.exe"
)
if not defined ISCC (
    echo [ERROR] Inno Setup 6 was not found. Install it from https://jrsoftware.org/isinfo.php
    echo         or run:  winget install JRSoftware.InnoSetup   then run installer.cmd again.
    goto :fail
)
echo [ok] Inno Setup: !ISCC!

rem ---------- 3. PyInstaller ----------
"%PY%" -m PyInstaller --version >nul 2>nul
if errorlevel 1 (
    echo [..] installing PyInstaller into .venv ^(needs internet^)
    "%PY%" -m pip install --disable-pip-version-check -q -r requirements-build.txt
    if errorlevel 1 ( echo [ERROR] could not install PyInstaller & goto :fail )
)

rem ---------- 4. version and BrfEditor.exe ----------
for /f "delims=" %%V in ('%PY% -c "from brfeditor.config import APP_VERSION;print(APP_VERSION)"') do set "APP_VERSION=%%V"
echo [..] making BrfEditor.exe %APP_VERSION% ^(PyInstaller, about a minute^)
if exist dist\BrfEditor rmdir /s /q dist\BrfEditor
"%PY%" -m PyInstaller --noconfirm --clean --log-level ERROR --distpath dist --workpath build\pyinstaller installer\BrfEditor.spec
if errorlevel 1 ( echo [ERROR] PyInstaller failed & goto :fail )
if not exist dist\BrfEditor\BrfEditor.exe ( echo [ERROR] dist\BrfEditor\BrfEditor.exe is missing & goto :fail )
echo [ok] dist\BrfEditor\BrfEditor.exe
if exist data\liblouis\liblouis.dll (
    xcopy /e /i /q /y data\liblouis dist\BrfEditor\data\liblouis >nul
)
if not exist dist\BrfEditor\data\liblouis\liblouis.dll (
    echo [WARNING] liblouis is not in the program: translation will use NVDA's liblouis if it is 64-bit.
)

rem ---------- 5. setup.exe ----------
echo [..] making the setup with Inno Setup
"!ISCC!" /Q /DAppVersion=%APP_VERSION% installer\BrfEditor.iss
if errorlevel 1 ( echo [ERROR] Inno Setup failed & goto :fail )
echo [ok] dist\BrfEditor-%APP_VERSION%-setup.exe
echo ===== installer finished successfully =====
set "BRF_NOPAUSE=%BRF_NOPAUSE_SAVED%"
if not "%BRF_NOPAUSE%"=="1" pause
endlocal & exit /b 0

:fail
echo ===== installer FAILED =====
set "BRF_NOPAUSE=%BRF_NOPAUSE_SAVED%"
if not "%BRF_NOPAUSE%"=="1" pause
endlocal & exit /b 1

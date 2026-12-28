@echo off
rem ======================================================================
rem  BRF Editor - INSTALLER : build, test, make BrfEditor.exe, make the setup
rem  Result: dist\BrfEditor-<version>-setup.exe
rem    installer.cmd          build + all tests + installer
rem    installer.cmd notest   skip the tests (faster)
rem  Needs NSIS 3 (https://nsis.sourceforge.io  or  winget install NSIS.NSIS).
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

rem ---------- 2. NSIS ----------
set "MAKENSIS="
for /f "delims=" %%M in ('where makensis 2^>nul') do if not defined MAKENSIS set "MAKENSIS=%%M"
for %%D in ("%ProgramFiles(x86)%\NSIS" "%ProgramFiles%\NSIS" "%LOCALAPPDATA%\Programs\NSIS") do (
    if not defined MAKENSIS if exist "%%~D\makensis.exe" set "MAKENSIS=%%~D\makensis.exe"
)
if not defined MAKENSIS (
    echo [ERROR] NSIS 3 was not found. Install it from https://nsis.sourceforge.io
    echo         or run:  winget install NSIS.NSIS   then run installer.cmd again.
    goto :fail
)
echo [ok] NSIS: !MAKENSIS!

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
rem the program must have its own liblouis: on many computers there is no other
if exist data\liblouis\liblouis.dll xcopy /e /i /q /y data\liblouis dist\BrfEditor\data\liblouis >nul
for %%F in (liblouis.dll tables\kn.tbl tables\en-ueb-g2.ctb) do if not exist "dist\BrfEditor\data\liblouis\%%F" (
    echo [ERROR] liblouis is not in the program: data\liblouis\%%F is missing. Run build.cmd when the internet works.
    goto :fail
)
echo [ok] liblouis is in the program

rem ---------- 5. setup.exe ----------
echo [..] making the setup with NSIS
"!MAKENSIS!" /V2 /DAPP_VERSION=%APP_VERSION% installer\BrfEditor.nsi
if errorlevel 1 ( echo [ERROR] NSIS failed & goto :fail )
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

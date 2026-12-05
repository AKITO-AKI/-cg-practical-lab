@echo off
setlocal
rem ============================================================
rem  CG PRACTICAL LAB - Easy Setup launcher (Windows)
rem
rem  Double-click this file. It only does three things:
rem    1. Checks that Windows PowerShell is available.
rem    2. If not running as administrator, re-launches itself
rem       elevated once (needed to copy files for After Effects).
rem       If you decline the UAC prompt, setup still continues
rem       without admin rights and only the After Effects step
rem       is skipped.
rem    3. Runs windows_setup.ps1 (the real installer) from this
rem       folder, then pauses so you can read the result.
rem
rem  All user-facing messages are Japanese and live in the .ps1,
rem  so this .bat is intentionally ASCII-only (no codepage issues
rem  with Japanese text in batch files).
rem ============================================================

set "SCRIPT_DIR=%~dp0"
set "PS1=%SCRIPT_DIR%windows_setup.ps1"

rem --- 1. PowerShell availability check -----------------------
where powershell.exe >nul 2>&1
if errorlevel 1 (
  echo Windows PowerShell was not found on this PC.
  echo Setup cannot continue. Please see 00_Hajimeni.md ^(manual steps^).
  echo.
  pause
  exit /b 1
)

if not exist "%PS1%" (
  echo windows_setup.ps1 was not found next to this file:
  echo   %PS1%
  echo Please keep windows_setup.bat and windows_setup.ps1 together
  echo in the installers folder.
  echo.
  pause
  exit /b 1
)

rem --- 2. One elevation attempt --------------------------------
rem fltmc succeeds only in an elevated process.
fltmc >nul 2>&1
if not errorlevel 1 goto :run
if defined CPL_SETUP_ELEVATION_TRIED goto :run
set "CPL_SETUP_ELEVATION_TRIED=1"
echo Requesting administrator rights for the After Effects step...
echo If a User Account Control dialog appears, please choose "Yes".
echo (Choosing "No" is OK: setup continues and only After Effects is skipped.)
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "try { Start-Process -FilePath $env:ComSpec -ArgumentList '/c \"\"%~f0\"\"' -Verb RunAs -ErrorAction Stop; exit 0 } catch { exit 1 }"
if not errorlevel 1 exit /b 0
echo.
echo Administrator rights were not granted. Continuing without them.
echo.

:run
rem --- 3. Run the real installer -------------------------------
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File "%PS1%"
set "RC=%ERRORLEVEL%"

echo.
echo Setup window finished. You can close this window.
pause
exit /b %RC%

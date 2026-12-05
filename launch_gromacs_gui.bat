@echo off
chcp 65001 >nul
set "REPO_ROOT=%~dp0"
if "%REPO_ROOT:~-1%"=="\" set "REPO_ROOT=%REPO_ROOT:~0,-1%"
cd /d "%REPO_ROOT%"

if exist "%REPO_ROOT%\miniconda3\python.exe" (
    set "PYTHON_EXE=%REPO_ROOT%\miniconda3\python.exe"
) else (
    set "PYTHON_EXE=python"
)

if exist "%REPO_ROOT%\miniconda3\pip_cache" (
    set "PIP_CACHE_DIR=%REPO_ROOT%\miniconda3\pip_cache"
)

for /f "tokens=*" %%a in ('powershell -NoProfile -Command "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; (Get-Content '%REPO_ROOT%\version.config' -Encoding UTF8 | ConvertFrom-Json).display_name"') do (
    set "APP_NAME=%%a"
)
for /f "tokens=*" %%a in ('powershell -NoProfile -Command "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; (Get-Content '%REPO_ROOT%\version.config' -Encoding UTF8 | ConvertFrom-Json).full_version"') do (
    set "APP_VERSION=%%a"
)

echo ============================================
echo   %APP_NAME% %APP_VERSION%
echo   Starting from source (%REPO_ROOT%)...
echo ============================================
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
"%PYTHON_EXE%" "%REPO_ROOT%\source\gromacs_gui_v4.py" %*
if errorlevel 1 pause

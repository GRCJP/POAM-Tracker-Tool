@echo off
REM POA&M Tool - Data Reset Utility for Windows

cd /d "%~dp0"

echo.
echo ================================================================
echo          POA&M Tool - Data Reset Utility
echo ================================================================
echo.

python reset_data.py %*

pause

@echo off
setlocal
cd /d "%~dp0"
"%~dp0runtime\python.exe" -I -B -X utf8 "%~dp0installer\image_components.py"
set "result=%errorlevel%"
pause
exit /b %result%

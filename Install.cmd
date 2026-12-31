@echo off
setlocal
cd /d "%~dp0"
if not exist "%~dp0runtime\python.exe" (
  echo Run the Windows x64 setup EXE first. Start Install.cmd from the installed folder.
  echo For the Python source package see README.md.
  pause
  exit /b 1
)
"%~dp0runtime\python.exe" -I -B -X utf8 "%~dp0installer\wizard.py" %*
if errorlevel 1 (
  echo Setup could not start. See START-HERE.md for help.
  pause
  exit /b 1
)

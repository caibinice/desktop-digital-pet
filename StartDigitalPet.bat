@echo off
setlocal EnableExtensions
set "HERE=%~dp0"
set "DIGITAL_PET_CONFIG=%HERE%config.json"

if exist "%HERE%DigitalPet.exe" (
  start "DigitalPet" "%HERE%DigitalPet.exe"
  exit /b 0
)

if exist "%HERE%dist\DigitalPet\DigitalPet.exe" (
  start "DigitalPet" "%HERE%dist\DigitalPet\DigitalPet.exe"
  exit /b 0
)

if exist "%HERE%src\main.py" (
  where pythonw >nul 2>nul
  if not errorlevel 1 (
    start "DigitalPet" /b pythonw "%HERE%src\main.py"
    exit /b 0
  )
  where python >nul 2>nul
  if not errorlevel 1 (
    start "DigitalPet" /b python "%HERE%src\main.py"
    exit /b 0
  )
)

echo DigitalPet.exe and a usable Python runtime were not found.
exit /b 1

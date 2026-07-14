@echo off
setlocal EnableExtensions
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv || goto :error
)

set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install --upgrade pip || goto :error
"%PY%" -m pip install -r requirements-dev.txt || goto :error
"%PY%" scripts\generate_assets.py --clean || goto :error
"%PY%" -m PyInstaller --noconfirm --clean --windowed --onedir --name DigitalPet --paths src --add-data "%CD%\assets;assets" --distpath dist --workpath build\pyinstaller --specpath build src\main.py || goto :error

copy /y StartDigitalPet.bat dist\DigitalPet\StartDigitalPet.bat >nul
copy /y StopDigitalPet.bat dist\DigitalPet\StopDigitalPet.bat >nul
copy /y PORTABLE_README.txt dist\DigitalPet\README.txt >nul
copy /y config.json dist\DigitalPet\config.json >nul

echo.
echo Portable build created: %CD%\dist\DigitalPet
echo Copy the whole DigitalPet folder to another Windows 10/11 computer.
exit /b 0

:error
echo.
echo Build failed with exit code %ERRORLEVEL%.
exit /b %ERRORLEVEL%

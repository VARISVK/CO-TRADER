@echo off
echo ================================
echo CO-TRADER .EXE Builder
echo ================================
echo.
echo Building standalone executable...
echo This may take several minutes...
echo.

REM Change to the technicality directory
cd /d "%~dp0"

REM Build the executable using PyInstaller
pyinstaller --clean CO-TRADER.spec

echo.
echo ================================
echo Build Complete!
echo ================================
echo.
echo The CO-TRADER.exe file is located in:
echo %cd%\dist\
echo.
echo You can now distribute the entire 'dist' folder
echo or just the CO-TRADER.exe file to your friends!
echo.
pause
@echo off
echo ==========================================
echo CO-TRADER Production Build Script
echo ==========================================
echo.

REM Change to the script directory
cd /d "%~dp0"

REM Set production environment
set CO_TRADER_ENV=production

echo [1/5] Preparing production environment...
echo Setting production mode: %CO_TRADER_ENV%
echo.

echo [2/5] Cleaning previous builds...
if exist "build" rmdir /s /q "build"
if exist "dist" rmdir /s /q "dist"
if exist "*.spec" del "*.spec"
echo Cleanup completed.
echo.

echo [3/5] Installing/Updating required packages...
pip install --upgrade pyinstaller
pip install --upgrade -r requirements.txt
echo.

echo [4/5] Building optimized executable...
echo This may take several minutes...
echo.

REM Use the optimized spec file
pyinstaller --clean CO-TRADER-optimized.spec

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo ==========================================
    echo BUILD FAILED!
    echo ==========================================
    echo Check the error messages above.
    pause
    exit /b 1
)

echo.
echo [5/5] Post-build optimizations...

REM Check if executable was created
if not exist "dist\CO-TRADER.exe" (
    echo ERROR: CO-TRADER.exe was not created!
    pause
    exit /b 1
)

REM Get file size
for %%A in ("dist\CO-TRADER.exe") do set size=%%~zA
set /a sizeMB=size/1024/1024

echo.
echo ==========================================
echo BUILD COMPLETED SUCCESSFULLY!
echo ==========================================
echo.
echo Production executable created:
echo Location: %cd%\dist\CO-TRADER.exe
echo Size: %sizeMB% MB
echo.
echo DISTRIBUTION PACKAGE:
echo 1. Copy the entire 'dist' folder to share with friends
echo 2. Or just copy CO-TRADER.exe (standalone executable)
echo.
echo PRODUCTION FEATURES ENABLED:
echo ✓ Optimized logging (errors only)
echo ✓ Memory optimization
echo ✓ Debug symbols stripped
echo ✓ UPX compression
echo ✓ Unused modules excluded
echo.
echo The executable is ready for distribution!
echo.

REM Create a simple distribution info file
echo CO-TRADER Production Build > "dist\BUILD_INFO.txt"
echo Build Date: %date% %time% >> "dist\BUILD_INFO.txt"
echo Build Size: %sizeMB% MB >> "dist\BUILD_INFO.txt"
echo. >> "dist\BUILD_INFO.txt"
echo INSTALLATION INSTRUCTIONS: >> "dist\BUILD_INFO.txt"
echo 1. Extract all files to a folder >> "dist\BUILD_INFO.txt"
echo 2. Run CO-TRADER.exe >> "dist\BUILD_INFO.txt"
echo 3. No Python installation required! >> "dist\BUILD_INFO.txt"

echo Build information saved to dist\BUILD_INFO.txt
echo.
pause
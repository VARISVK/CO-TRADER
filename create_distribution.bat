@echo off
echo ==========================================
echo CO-TRADER Distribution Package Creator
echo ==========================================
echo.

REM Create distribution folder
set DIST_FOLDER=CO-TRADER_Distribution
if exist "%DIST_FOLDER%" rmdir /s /q "%DIST_FOLDER%"
mkdir "%DIST_FOLDER%"

echo [1/4] Copying main executable...
copy "dist\CO-TRADER.exe" "%DIST_FOLDER%\"

echo [2/4] Copying documentation...
copy "DISTRIBUTION_GUIDE.md" "%DIST_FOLDER%\README.md"
copy "USER_GUIDE.md" "%DIST_FOLDER%\" 2>nul
copy "TESTING_GUIDE.md" "%DIST_FOLDER%\" 2>nul

echo [3/4] Copying learning resources...
copy "sl_learning.html" "%DIST_FOLDER%\" 2>nul
copy "tp_learning.html" "%DIST_FOLDER%\" 2>nul

echo [4/4] Creating distribution info...
echo CO-TRADER Production Distribution > "%DIST_FOLDER%\BUILD_INFO.txt"
echo Build Date: %date% %time% >> "%DIST_FOLDER%\BUILD_INFO.txt"
echo. >> "%DIST_FOLDER%\BUILD_INFO.txt"
echo CONTENTS: >> "%DIST_FOLDER%\BUILD_INFO.txt"
echo - CO-TRADER.exe (Main Application) >> "%DIST_FOLDER%\BUILD_INFO.txt"
echo - README.md (Installation Guide) >> "%DIST_FOLDER%\BUILD_INFO.txt"
echo - Learning resources (HTML files) >> "%DIST_FOLDER%\BUILD_INFO.txt"
echo. >> "%DIST_FOLDER%\BUILD_INFO.txt"
echo INSTALLATION: >> "%DIST_FOLDER%\BUILD_INFO.txt"
echo 1. Run CO-TRADER.exe >> "%DIST_FOLDER%\BUILD_INFO.txt"
echo 2. No Python required! >> "%DIST_FOLDER%\BUILD_INFO.txt"

echo.
echo ==========================================
echo DISTRIBUTION PACKAGE CREATED!
echo ==========================================
echo.
echo 📦 Package Location: %cd%\%DIST_FOLDER%
echo 📋 Ready to share with friends!
echo.
echo CONTENTS:
dir "%DIST_FOLDER%" /b
echo.
echo 🚀 Your friends can now run CO-TRADER without Python!
echo.
pause
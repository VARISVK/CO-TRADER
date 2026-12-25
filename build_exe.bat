@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt "pyinstaller>=6.9" || exit /b 1
python -m PyInstaller --clean --noconfirm CO-TRADER.spec || exit /b 1
echo Built dist\CO-TRADER.exe
pause

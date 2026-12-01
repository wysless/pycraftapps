@echo off
setlocal
cd /d "%~dp0\.."

echo ==================================================
echo   PyCraftApps - Packaging All Applications (.exe)
echo ==================================================
echo.

python -c "import PyInstaller" 2>nul
if errorlevel 1 (
    echo [ERROR] PyInstaller is not installed.
    echo Install it with: pip install -r requirements-dev.txt
    echo.
    pause
    exit /b 1
)

python build\build_all.py
set ERR=%ERRORLEVEL%

echo.
if %ERR% equ 0 (
    echo Done! Check the "dist\windows" folder for your .exe files.
) else (
    echo Build failed with exit code %ERR%.
)
pause
exit /b %ERR%

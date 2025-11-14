@echo off
echo 🇳🇵 Nepal Legal Assistant - Quick Start
echo =====================================

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python not found. Please install Python 3.8+ from https://python.org
    pause
    exit /b 1
)

REM Check if we're in the right directory
if not exist "backend\" (
    echo ❌ Please run this script from the nepali_legal_app directory
    pause
    exit /b 1
)

echo ✅ Python found
echo 📦 Installing dependencies...

REM Install dependencies
cd backend
pip install -r requirements.txt
if errorlevel 1 (
    echo ❌ Failed to install dependencies
    pause
    exit /b 1
)

echo ✅ Dependencies installed

REM Copy required files from parent directory if they exist
cd ..
if exist "..\vector.py" (
    copy "..\vector.py" "backend\vector.py" >nul
    echo ✅ Copied vector.py
)

if exist "..\document.pdf" (
    copy "..\document.pdf" "backend\document.pdf" >nul
    echo ✅ Copied document.pdf
)

echo.
echo 🚀 Starting Nepal Legal Assistant...
echo ===================================
echo Server will start at: http://localhost:8000
echo Press Ctrl+C to stop the server
echo.

REM Start the application
cd backend
python main.py

pause

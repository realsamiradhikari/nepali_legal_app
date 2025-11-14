@echo off
REM Nepal Legal Assistant Quick Launcher
echo 🇳🇵 Nepal Legal Assistant - Starting...
echo =====================================

cd /d "%~dp0backend"

echo 📚 Loading legal documents...
echo 🤖 Starting AI assistant...
echo 🌐 Web interface will be available at: http://localhost:8000
echo.
echo Press Ctrl+C to stop the server
echo =====================================

"C:/Users/Pranav/.pyenv/pyenv-win/versions/3.11.9/python.exe" main.py

pause

@echo off
echo 🚀 Restarting Nepal Legal Assistant with Performance Optimizations...
echo ========================================================

REM Stop any running instances
taskkill /f /im python.exe 2>nul

echo ⏳ Starting optimized server...
cd /d "%~dp0backend"

echo 📈 Performance Improvements:
echo   ✅ Async processing
echo   ✅ Response caching
echo   ✅ Reduced context window
echo   ✅ Faster retry logic
echo   ✅ Connection pooling
echo   ✅ Typing indicators
echo.
echo 🌐 Server starting at: http://localhost:8000
echo ========================================================

"C:/Users/Pranav/.pyenv/pyenv-win/versions/3.11.9/python.exe" main.py

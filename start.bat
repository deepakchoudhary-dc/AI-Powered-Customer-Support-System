@echo off
echo ==========================================
echo   AI Customer Support System - Streamlit
echo ==========================================
echo.

echo Checking Python installation...
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.8 or higher
    pause
    exit /b 1
)

echo Python found!
echo.

echo Installing/upgrading required packages...
pip install -r requirements.txt

if errorlevel 1 (
    echo ERROR: Failed to install requirements
    pause
    exit /b 1
)

echo.
echo ==========================================
echo   Starting AI Customer Support System
echo ==========================================
echo.
echo The application will open in your browser at:
echo http://localhost:8501
echo.
echo Press Ctrl+C to stop the application
echo.

:: Set environment variables for demo
set OLLAMA_API_URL=http://localhost:11434
set OLLAMA_MODEL=qwen:1.7b

:: Start Streamlit
streamlit run streamlit_app.py --server.port 8501 --server.address 0.0.0.0

pause

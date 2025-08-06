# AI Customer Support System - PowerShell Startup Script

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  AI Customer Support System - Streamlit" -ForegroundColor Cyan  
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

# Check Python installation
Write-Host "Checking Python installation..." -ForegroundColor Yellow

try {
    $pythonVersion = python --version 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "Python found: $pythonVersion" -ForegroundColor Green
    } else {
        throw "Python not found"
    }
} catch {
    Write-Host "ERROR: Python is not installed or not in PATH" -ForegroundColor Red
    Write-Host "Please install Python 3.8 or higher" -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host ""

# Install requirements
Write-Host "Installing/upgrading required packages..." -ForegroundColor Yellow

try {
    pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to install requirements"
    }
    Write-Host "Requirements installed successfully!" -ForegroundColor Green
} catch {
    Write-Host "ERROR: Failed to install requirements" -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "   Starting AI Customer Support System" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

Write-Host "The application will open in your browser at:" -ForegroundColor Green
Write-Host "http://localhost:8501" -ForegroundColor Green
Write-Host ""
Write-Host "Demo Credentials:" -ForegroundColor Yellow
Write-Host "- Username: demo@example.com (Customer)" -ForegroundColor White
Write-Host "- Username: admin (Admin features)" -ForegroundColor White
Write-Host "- Username: agent (Agent features)" -ForegroundColor White
Write-Host "- Or click 'Demo Mode' for quick access" -ForegroundColor White
Write-Host ""
Write-Host "Features Available:" -ForegroundColor Yellow
Write-Host "✓ AI-powered chat (demo mode)" -ForegroundColor Green
Write-Host "✓ Support ticket system" -ForegroundColor Green
Write-Host "✓ Admin dashboard" -ForegroundColor Green
Write-Host "✓ Real-time conversation interface" -ForegroundColor Green
Write-Host ""
Write-Host "Press Ctrl+C to stop the application" -ForegroundColor Cyan
Write-Host ""

# Set environment variables
$env:OLLAMA_API_URL = "http://localhost:11434"
$env:OLLAMA_MODEL = "qwen:1.7b"

# Start Streamlit
try {
    streamlit run streamlit_app.py --server.port 8501 --server.address 0.0.0.0
} catch {
    Write-Host "ERROR: Failed to start Streamlit" -ForegroundColor Red
    Write-Host "Make sure Streamlit is installed correctly" -ForegroundColor Red
}

Read-Host "Press Enter to exit"

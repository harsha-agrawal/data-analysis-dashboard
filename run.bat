@echo off
SETLOCAL EnableDelayedExpansion

echo ====================================================================
echo 🚀 Lumen Enterprise Analytics Stack Setup and Launcher
echo ====================================================================

:: Force Python to use UTF-8 encoding for standard I/O (prevents emoji print crashes)
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1

:: Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python is not installed or not in PATH. Please install Python.
    exit /b 1
)

:: Define environment directory
set "VENV_DIR=.venv"

:: Check if virtual environment exists, if not create it
if not exist "%VENV_DIR%" (
    echo 📦 Creating virtual environment in %VENV_DIR%...
    python -m venv %VENV_DIR%
    if errorlevel 1 (
        echo ❌ Failed to create virtual environment.
        exit /b 1
    )
)

:: Activate virtual environment
echo 🔌 Activating virtual environment...
call "%VENV_DIR%\Scripts\activate.bat"
if errorlevel 1 (
    echo ❌ Failed to activate virtual environment.
    exit /b 1
)

:: Upgrade pip
echo 🆙 Upgrading pip...
python -m pip install --upgrade pip

:: Install all requirements together to resolve version conflicts
echo 📦 Installing frontend and backend requirements...
pip install -r streamlit-dashboard\backend\requirements.txt -r streamlit-dashboard\requirements.txt
if errorlevel 1 (
    echo ❌ Failed to install requirements.
    exit /b 1
)

:: Downgrade bcrypt to 4.0.1 for passlib compatibility (fixes 72-byte error and attribute error)
echo 🔧 Pinned bcrypt version for passlib compatibility...
pip install bcrypt==4.0.1
if errorlevel 1 (
    echo ❌ Failed to configure bcrypt dependency.
    exit /b 1
)

:: Install email-validator required by Pydantic
echo 📧 Installing email-validator dependency for Pydantic...
pip install email-validator
if errorlevel 1 (
    echo ❌ Failed to install email-validator.
    exit /b 1
)

echo ✅ All requirements installed successfully!
echo 🚀 Starting the application stack...

:: Run the run_all.py script
python streamlit-dashboard\run_all.py

pause

#!/bin/bash

# Force Python to use UTF-8 encoding for standard I/O
export PYTHONIOENCODING=utf-8
export PYTHONUTF8=1

# Check if Python is installed
if ! command -v python &> /dev/null && ! command -v python3 &> /dev/null; then
    echo "❌ Python is not installed. Please install Python."
    exit 1
fi

# Detect Python command
PY_CMD="python"
if ! command -v python &> /dev/null; then
    PY_CMD="python3"
fi

VENV_DIR=".venv"

# Create virtual environment if it doesn't exist
if [ ! -d "$VENV_DIR" ]; then
    echo "📦 Creating virtual environment in $VENV_DIR..."
    $PY_CMD -m venv "$VENV_DIR"
    if [ $? -ne 0 ]; then
        echo "❌ Failed to create virtual environment."
        exit 1
    fi
fi

# Activate virtual environment
echo "🔌 Activating virtual environment..."
source "$VENV_DIR/bin/activate"
if [ $? -ne 0 ]; then
    echo "❌ Failed to activate virtual environment."
    exit 1
fi

# Upgrade pip
echo "🆙 Upgrading pip..."
python -m pip install --upgrade pip

# Install requirements
echo "📦 Installing frontend and backend requirements..."
pip install -r streamlit-dashboard/backend/requirements.txt -r streamlit-dashboard/requirements.txt
if [ $? -ne 0 ]; then
    echo "❌ Failed to install requirements."
    exit 1
fi

# Pin bcrypt and install email-validator
echo "🔧 Configuring bcrypt and email-validator dependencies..."
pip install bcrypt==4.0.1 email-validator
if [ $? -ne 0 ]; then
    echo "❌ Failed to install additional dependencies."
    exit 1
fi

echo "✅ All requirements installed successfully!"
echo "🚀 Starting the application stack..."

# Run the project
python streamlit-dashboard/run_all.py

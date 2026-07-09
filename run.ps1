# Force Python to use UTF-8 encoding
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"

# Check if Python is installed
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Error "Python is not installed or not in PATH. Please install Python."
    Exit
}

$VENV_DIR = ".venv"

# Create virtual environment if it doesn't exist
if (-not (Test-Path -Path $VENV_DIR)) {
    Write-Host "Creating virtual environment in $VENV_DIR..."
    python -m venv $VENV_DIR
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Failed to create virtual environment."
        Exit
    }
}

# Activate virtual environment
Write-Host "Activating virtual environment..."
. $VENV_DIR/Scripts/Activate.ps1

# Upgrade pip
Write-Host "Upgrading pip..."
python -m pip install --upgrade pip

# Install requirements
Write-Host "Installing frontend and backend requirements..."
pip install -r streamlit-dashboard/backend/requirements.txt -r streamlit-dashboard/requirements.txt
if ($LASTEXITCODE -ne 0) {
    Write-Error "Failed to install requirements."
    Exit
}

# Pin bcrypt and install email-validator
Write-Host "Configuring bcrypt and email-validator dependencies..."
pip install bcrypt==4.0.1 email-validator
if ($LASTEXITCODE -ne 0) {
    Write-Error "Failed to install additional dependencies."
    Exit
}

Write-Host "All requirements installed successfully!"
Write-Host "Starting the application stack..."

# Run the project
python streamlit-dashboard/run_all.py

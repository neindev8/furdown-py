#!/bin/bash

echo "============================================"
echo " furdown-py - Setup and Launch"
echo "============================================"
echo

# Check for Python
if ! command -v python3 &> /dev/null; then
    echo "[ERROR] Python 3 not found"
    echo "Please install Python 3.10+ from your package manager"
    exit 1
fi

PYVER=$(python3 --version 2>&1 | cut -d' ' -f2)
echo "Found Python $PYVER"

# Check if venv exists
if [ ! -d "venv" ]; then
    echo
    echo "Creating virtual environment..."
    python3 -m venv venv
    if [ $? -ne 0 ]; then
        echo "[ERROR] Failed to create virtual environment"
        exit 1
    fi
    echo "Virtual environment created."
fi

# Activate venv
source venv/bin/activate

# Check/install dependencies
echo
echo "Checking dependencies..."

python -c "import httpx" 2>/dev/null || {
    echo "Installing httpx..."
    pip install httpx -q
}

python -c "import platformdirs" 2>/dev/null || {
    echo "Installing platformdirs..."
    pip install platformdirs -q
}

python -c "from PyQt6.QtWidgets import QApplication" 2>/dev/null || {
    echo "Installing PyQt6 (this may take a moment)..."
    pip install PyQt6 PyQt6-WebEngine -q
}

# Verify
echo
echo "Verifying installation..."
python -c "import httpx; from PyQt6.QtWidgets import QApplication; import platformdirs; print('All dependencies OK')"
if [ $? -ne 0 ]; then
    echo
    echo "[ERROR] Some dependencies failed to install."
    echo "Try running: pip install -r requirements.txt"
    exit 1
fi

# Launch
echo
echo "============================================"
echo " Launching furdown-py..."
echo "============================================"
echo

python main.py "$@"

#!/bin/bash
# POA&M Tool Launcher for Mac
# This script activates the virtual environment and launches the GUI

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "🛡️  POA&M Vulnerability Scan Tool 🛡️"
echo "======================================"
echo "📍 Working directory: $SCRIPT_DIR"
echo "🔧 Activating virtual environment..."

# Check if virtual environment exists
if [ ! -d ".venv" ]; then
    echo "❌ Virtual environment not found!"
    echo "Run the rebuild script first to set up the environment."
    exit 1
fi

# Activate virtual environment and launch GUI
source .venv/bin/activate

echo "✅ Virtual environment activated"
echo "🚀 Launching POA&M Tool GUI..."

# Launch the GUI application
python gui/app.py

echo "👋 POA&M Tool session ended"

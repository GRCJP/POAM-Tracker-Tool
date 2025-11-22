#!/bin/bash
# POA&M Tool Launcher - Mac Terminal Script
# Double-click this file to launch the POA&M Tool

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "🛡️  POA&M Vulnerability Scan Tool 🛡️"
echo "======================================"
echo "📁 Working directory: $SCRIPT_DIR"

# Check if virtual environment exists
if [ ! -d ".venv" ]; then
    echo "❌ Virtual environment not found!"
    echo "Please run the rebuild script first."
    read -p "Press Enter to exit..."
    exit 1
fi

echo "🔧 Activating virtual environment..."
source .venv/bin/activate

echo "🚀 Launching POA&M Tool..."
python3 main.py

echo "👋 POA&M Tool session ended"
read -p "Press Enter to close..."

#!/usr/bin/env python3
"""
Cross-Platform Launcher for POA&M Tool
Works on Windows, Mac, and Linux - just double-click to run!
"""
import os
import sys
import subprocess
from pathlib import Path

def show_banner():
    """Display cool ASCII art banner"""
    banner = """
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║   ██████╗  ██████╗  █████╗ ██╗  ██╗███╗   ███╗              ║
║   ██╔══██╗██╔═══██╗██╔══██╗██║ ██╔╝████╗ ████║              ║
║   ██████╔╝██║   ██║███████║█████╔╝ ██╔████╔██║              ║
║   ██╔═══╝ ██║   ██║██╔══██║██╔═██╗ ██║╚██╔╝██║              ║
║   ██║     ╚██████╔╝██║  ██║██║  ██╗██║ ╚═╝ ██║              ║
║   ╚═╝      ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝     ╚═╝              ║
║                                                              ║
║        🛡️  VULNERABILITY SCAN TOOL  🛡️                      ║
║                                                              ║
║   📊 Convert Qualys CSV → Excel POA&M Reports               ║
║   🎯 FECCI Compliance Ready                                  ║
║   ⚡ Fast Application Grouping                               ║
║   👥 Auto POC Assignment                                     ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝

🚀 Starting POA&M Tool...
"""
    print(banner)

def find_python():
    """Find the best Python executable to use"""
    tool_dir = Path(__file__).parent
    venv_dir = tool_dir / ".venv"
    
    # Check for virtual environment first
    if venv_dir.exists():
        if os.name == 'nt':  # Windows
            python_exe = venv_dir / "Scripts" / "python.exe"
        else:  # Mac/Linux
            python_exe = venv_dir / "bin" / "python"
        
        if python_exe.exists():
            print(f"✅ Found virtual environment: {python_exe}")
            return str(python_exe)
    
    # Fallback to system Python
    for python_cmd in ['python3', 'python']:
        try:
            result = subprocess.run([python_cmd, '--version'], 
                                  capture_output=True, text=True)
            if result.returncode == 0:
                print(f"✅ Using system Python: {python_cmd}")
                return python_cmd
        except FileNotFoundError:
            continue
    
    return None

def check_dependencies(python_exe):
    """Check if required dependencies are installed"""
    try:
        result = subprocess.run([python_exe, '-c', 
                               'import pandas, openpyxl, tkinter; print("Dependencies OK")'],
                              capture_output=True, text=True)
        if result.returncode == 0:
            print("✅ All dependencies available")
            return True
        else:
            print("⚠️  Some dependencies may be missing")
            return False
    except Exception:
        print("⚠️  Could not verify dependencies")
        return False

def main():
    """Launch the POA&M tool with style"""
    show_banner()
    
    # Change to tool directory
    tool_dir = Path(__file__).parent
    os.chdir(tool_dir)
    print(f"📁 Working directory: {tool_dir}")
    
    # Find Python executable
    python_exe = find_python()
    if not python_exe:
        print("❌ Error: Could not find Python executable!")
        print("Please ensure Python 3.10+ is installed and accessible.")
        input("Press Enter to exit...")
        sys.exit(1)
    
    # Check dependencies
    check_dependencies(python_exe)
    
    # Launch the main application
    try:
        print("🚀 Launching POA&M Tool GUI...")
        print("   (This may take a moment to load...)")
        
        # Run main.py with the found Python executable
        result = subprocess.run([python_exe, 'main.py'], 
                              cwd=tool_dir)
        
        if result.returncode == 0:
            print("✅ POA&M Tool session completed successfully!")
        else:
            print(f"⚠️  POA&M Tool exited with code: {result.returncode}")
            
    except KeyboardInterrupt:
        print("\n👋 POA&M Tool session cancelled by user")
    except Exception as e:
        print(f"❌ Error launching POA&M Tool: {e}")
        print("\nTroubleshooting:")
        print("1. Ensure Python 3.10+ is installed")
        print("2. Install dependencies: pip install -r requirements.txt")
        print("3. Check that all files are in the correct directory")
        input("Press Enter to exit...")
        sys.exit(1)
    
    # Keep window open on Windows
    if os.name == 'nt':
        input("Press Enter to exit...")

if __name__ == "__main__":
    main()

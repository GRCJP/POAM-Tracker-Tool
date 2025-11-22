"""
Legacy GUI entry point for packaging a dedicated executable.
This launches the original GUI (gui/main_window.py) directly.
"""

import sys
from pathlib import Path

# Ensure project root on path
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from gui.main_window import run_gui_mode

def main():
    run_gui_mode("reports")

if __name__ == "__main__":
    main()

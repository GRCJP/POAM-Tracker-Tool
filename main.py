#!/usr/bin/env python3
"""
POA&M Vulnerability Scan Tool - Main Entry Point

This tool converts Qualys CSV exports into color-formatted POA&M Excel reports
with enhanced grouping by application and improved finding descriptions.

Usage:
    GUI Mode: python main.py
    CLI Mode: python main.py --cli path/to/qualys.csv --output reports

Author: Senior Python Application Engineer
Version: 1.0.0
"""

import argparse
import sys
import logging
from pathlib import Path

# Setup basic logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def setup_environment():
    """Setup the application environment and paths."""
    # Add current directory to Python path for imports
    current_dir = Path(__file__).parent
    if str(current_dir) not in sys.path:
        sys.path.insert(0, str(current_dir))
    
    # Create reports directory if it doesn't exist
    reports_dir = current_dir / "reports"
    reports_dir.mkdir(exist_ok=True)
    
    return current_dir, reports_dir


def run_cli_mode(csv_file: str, output_dir: str, baseline: str | None = None, baseline_file: str | None = None):
    """
    Run the application in CLI mode.
    
    Args:
        csv_file: Path to the Qualys CSV file
        output_dir: Output directory for the POA&M report
    """
    try:
        from core.original_processor import run_cli_mode as processor_cli
        processor_cli(csv_file, output_dir, baseline=baseline, baseline_file=baseline_file)
    except ImportError as e:
        logger.error(f"Failed to import core processor: {e}")
        print("❌ Error: Could not load the core processing module.")
        print("Please ensure all required dependencies are installed.")
        sys.exit(1)
    except Exception as e:
        logger.error(f"CLI processing failed: {e}")
        print(f"❌ Error: {e}")
        sys.exit(1)


def run_gui_mode(default_output: str = "reports"):
    """
    Run the application in GUI mode.
    
    Args:
        default_output: Default output directory
    """
    try:
        from gui.main_window import run_gui_mode as gui_runner
        gui_runner(default_output)
    except ImportError as e:
        logger.error(f"Failed to import GUI module: {e}")
        print("❌ Error: Could not load the GUI module.")
        print("This might be due to missing tkinter or other GUI dependencies.")
        print("Try running in CLI mode instead: python main.py --cli <csv_file>")
        sys.exit(1)
    except Exception as e:
        logger.error(f"GUI startup failed: {e}")
        print(f"❌ Error: GUI failed to start: {e}")
        print("Try running in CLI mode instead: python main.py --cli <csv_file>")
        sys.exit(1)

def run_interactive_app():
    """Run the new interactive desktop application (gui/app.py)."""
    try:
        from gui.app import run_app
        run_app()
    except ImportError as e:
        logger.error(f"Failed to import interactive app: {e}")
        print("❌ Error: Could not load the interactive application module.")
        print("Ensure dependencies like tkinter, pandas, and openpyxl are installed.")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Interactive app startup failed: {e}")
        print(f"❌ Error: Interactive app failed to start: {e}")
        sys.exit(1)


def validate_cli_arguments(args):
    """
    Validate CLI arguments.
    
    Args:
        args: Parsed command line arguments
    
    Returns:
        bool: True if arguments are valid
    """
    if not args.cli:
        return False
    
    csv_path = Path(args.cli)
    if not csv_path.exists():
        print(f"❌ Error: CSV file not found: {csv_path}")
        return False
    
    if not csv_path.suffix.lower() == '.csv':
        print(f"⚠️  Warning: File does not have .csv extension: {csv_path}")
        response = input("Continue anyway? (y/N): ").strip().lower()
        if response not in ['y', 'yes']:
            return False
    
    return True


def print_banner():
    """Print application banner."""
    banner = """
================================================================
                POA&M Vulnerability Scan Tool                
                                                              
  Converts Qualys CSV exports into formatted POA&M reports   
  with enhanced application grouping and control mapping      
================================================================
"""
    print(banner)


def print_help_info():
    """Print additional help information."""
    help_text = """
EXAMPLES:
    # Launch GUI mode
    python main.py
    
    # Process CSV in CLI mode
    python main.py --cli "VM_vulns_2024-01-15.csv"
    
    # Specify custom output directory
    python main.py --cli "scan_results.csv" --output "C:/Reports"

FEATURES:
    * Automatic header detection in CSV files
    * Enhanced application grouping (Chrome, Firefox, Adobe, etc.)
    * SI-2 control mapping with vulnerability keywords
    * Color-coded severity levels in Excel output
    * Detailed asset-level tracking
    * SLA due date calculation
    * Cross-platform support (Windows/macOS/Linux)

REQUIREMENTS:
    - Python 3.10+
    - pandas, openpyxl, python-dateutil
    - tkinter (for GUI mode)

For more information, see README.md
"""
    print(help_text)


def main():
    """Main application entry point."""
    
    # Setup environment
    try:
        current_dir, reports_dir = setup_environment()
    except Exception as e:
        print(f"❌ Error setting up environment: {e}")
        sys.exit(1)
    
    # Parse command line arguments
    parser = argparse.ArgumentParser(
        description="POA&M Vulnerability Scan Tool - Convert Qualys CSV to POA&M Excel reports",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="For GUI mode, simply run without arguments: python main.py"
    )
    
    parser.add_argument(
        "--cli",
        metavar="CSV_FILE",
        help="CSV file path for CLI mode processing"
    )
    
    parser.add_argument(
        "--output",
        metavar="OUTPUT_DIR",
        default="reports",
        help="Output directory for generated reports (default: reports)"
    )
    
    # Baseline comparison options (CLI mode only)
    parser.add_argument(
        "--baseline",
        metavar="MODE",
        choices=["latest", "none"],
        default="latest",
        help="Baseline mode for comparisons: 'latest' (default) or 'none'"
    )
    parser.add_argument(
        "--baseline-file",
        metavar="SNAPSHOT_JSON",
        help="Path to a specific snapshot JSON file to use as baseline (overrides --baseline)"
    )
    
    parser.add_argument(
        "--version",
        action="version",
        version="POA&M Vulnerability Scan Tool v1.0.0"
    )
    
    parser.add_argument(
        "--info",
        action="store_true",
        help="Show additional help and examples"
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Launch the new interactive desktop application"
    )
    parser.add_argument(
        "--legacy",
        action="store_true",
        help="Launch the legacy GUI (original main window)"
    )
    
    # Parse arguments
    args = parser.parse_args()
    
    # Handle special flags
    if args.info:
        print_banner()
        print_help_info()
        return
    
    # Print banner for interactive modes
    if args.cli or len(sys.argv) == 1 or args.interactive or args.legacy:
        print_banner()
    
    # Determine mode and run
    if args.cli:
        # CLI Mode
        print("Running in CLI mode...")
        if not validate_cli_arguments(args):
            sys.exit(1)
        print(f"Input file: {args.cli}")
        print(f"Output directory: {args.output}")
        if args.baseline_file:
            print(f"Baseline: file -> {args.baseline_file}")
        else:
            print(f"Baseline: {args.baseline}")
        print()
        try:
            run_cli_mode(args.cli, args.output, baseline=args.baseline, baseline_file=args.baseline_file)
        except Exception as e:
            logger.exception("Unexpected error in CLI mode")
            print(f"\nUnexpected error: {e}")
            print("Please check the logs for more details.")
            sys.exit(1)
    elif args.legacy:
        # Explicitly launch legacy GUI
        print("Launching Legacy GUI mode...")
        print("   Use --interactive to launch the Interactive App (default)")
        print("   Use --cli flag for command-line processing")
        print("   Use --info flag for more help and examples")
        print()
        run_gui_mode(args.output)
    elif args.interactive or len(sys.argv) == 1:
        # New interactive desktop app
        print("Launching Interactive App...")
        run_interactive_app()
    else:
        # Fallback: default to interactive app
        print("Launching Interactive App (default)...")
        run_interactive_app()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user")
        sys.exit(0)
    except Exception as e:
        logger.exception("Unexpected error in main application")
        print(f"\nUnexpected error: {e}")
        print("Please check the logs for more details.")
        sys.exit(1)

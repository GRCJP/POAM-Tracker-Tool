#!/usr/bin/env python3
"""
Smoke test for gui.app module
Tests basic functionality without requiring user interaction
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

def smoke_test():
    """Run basic smoke test on InteractivePOAMApp"""
    try:
        import gui.app
        print("[OK] Successfully imported gui.app")
        
        # Create app instance
        app = gui.app.InteractivePOAMApp()
        print("[OK] Successfully created InteractivePOAMApp instance")
        
        # Test basic methods
        app.apply_filters()
        print("[OK] apply_filters() executed successfully")
        
        app.clear_filters()
        print("[OK] clear_filters() executed successfully")
        
        app._search_nav("down")
        print("[OK] _search_nav() executed successfully")
        
        app.on_select_row(None)
        print("[OK] on_select_row() executed successfully")
        
        # Clean up
        app.root.destroy()
        print("[OK] App cleanup successful")
        
        print("Smoke test passed [SUCCESS]")
        return True
        
    except Exception as e:
        print(f"[FAIL] Smoke test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = smoke_test()
    sys.exit(0 if success else 1)

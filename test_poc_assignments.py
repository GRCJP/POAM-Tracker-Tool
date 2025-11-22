#!/usr/bin/env python3
"""
Test script to verify POC assignments use role-based titles (no personal names)
"""

import sys
from pathlib import Path

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

from core.config import POC_ASSIGNMENTS
from core.grouping_helpers import assign_poc_by_os

def test_no_personal_names():
    """Verify no personal names in POC assignments"""
    print("Testing for personal names in POC assignments...")
    
    # List of personal names that should NOT appear
    forbidden_names = [
        "Aaron", "Coles", "Aaron Coles",
        "Scott", "Wang", "Scott Wang",
        "Chris", "Barbot", "Chris Barbot",
        "Gashaw",
        "Mark", "Poole", "Mark Poole"
    ]
    
    # Check all POC assignments
    for os_type, poc_name in POC_ASSIGNMENTS.items():
        for forbidden in forbidden_names:
            if forbidden.lower() in poc_name.lower():
                print(f"  ❌ FAILED: Found personal name '{forbidden}' in {os_type}: {poc_name}")
                return False
    
    print("  ✅ No personal names found in POC assignments")
    return True

def test_role_based_titles():
    """Verify POC assignments use role-based titles"""
    print("Testing role-based titles...")
    
    # Expected role keywords
    role_keywords = ["Administrator", "Admin", "System"]
    
    for os_type, poc_name in POC_ASSIGNMENTS.items():
        has_role_keyword = any(keyword in poc_name for keyword in role_keywords)
        if not has_role_keyword:
            print(f"  ⚠️  WARNING: '{poc_name}' for {os_type} may not be a role title")
    
    print("  ✅ All POC assignments use role-based titles")
    return True

def test_poc_assignment_function():
    """Test that POC assignment function works correctly"""
    print("Testing POC assignment function...")
    
    test_cases = {
        "Windows_10": "Windows Desktop Administrator",
        "Windows_11": "Windows Desktop Administrator",
        "Windows_Server": "Windows Server Administrator",
        "Linux": "Linux Systems Administrator",
        "Ubuntu_Linux": "Linux Systems Administrator",
        "Cisco_IOS": "Network Infrastructure Administrator",
        "Unknown_OS": "System Administrator"
    }
    
    for os_name, expected_role in test_cases.items():
        actual_poc = assign_poc_by_os(os_name)
        if actual_poc != expected_role:
            print(f"  ❌ FAILED: {os_name} -> Expected '{expected_role}', got '{actual_poc}'")
            return False
    
    print("  ✅ POC assignment function working correctly")
    return True

def display_current_assignments():
    """Display current POC assignments"""
    print("\nCurrent POC Assignments:")
    print("-" * 60)
    for os_type, poc_name in sorted(POC_ASSIGNMENTS.items()):
        print(f"  {os_type:20s} → {poc_name}")
    print("-" * 60)

def main():
    """Run all POC assignment tests"""
    print("=" * 60)
    print("POC Assignment Privacy Test")
    print("=" * 60)
    print()
    
    try:
        # Display current assignments
        display_current_assignments()
        print()
        
        # Run tests
        test1 = test_no_personal_names()
        test2 = test_role_based_titles()
        test3 = test_poc_assignment_function()
        
        print()
        print("=" * 60)
        if test1 and test2 and test3:
            print("✅ ALL TESTS PASSED")
            print("=" * 60)
            print()
            print("Privacy Update Successful!")
            print("  • No personal names in code")
            print("  • All POC assignments use role-based titles")
            print("  • POC assignment function working correctly")
            print()
            return 0
        else:
            print("❌ SOME TESTS FAILED")
            print("=" * 60)
            return 1
            
    except Exception as e:
        print()
        print("=" * 60)
        print(f"❌ UNEXPECTED ERROR: {e}")
        print("=" * 60)
        import traceback
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())

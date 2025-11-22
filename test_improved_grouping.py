#!/usr/bin/env python3
"""Test the improved grouping logic to show before/after comparison."""

import sys
from pathlib import Path

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

from core.grouping_helpers import extract_vulnerability_pattern

# Test cases from the actual report
test_cases = [
    # Zoom variants (should all become "Zoom_Desktop_Client")
    ("Zoom Desktop Client Security Update", "Zoom_Desktop_Client"),
    ("Zoom Workplace Apps Vulnerability", "Zoom_Desktop_Client"),
    ("Zoom Apps Multiple Vulnerabilities", "Zoom_Desktop_Client"),
    ("Zoom Clients Improper Authentication", "Zoom_Desktop_Client"),
    
    # Apache variants (should be sub-categorized)
    ("Apache Tomcat Remote Code Execution", "Apache_Tomcat"),
    ("Apache HTTP Server Buffer Overflow", "Apache_HTTP_Server"),
    ("Apache Web Server Vulnerability", "Apache_HTTP_Server"),
    ("Apache Commons Text Vulnerability", "Apache_Commons_Libraries"),
    ("Apache Subversion Multiple Vulnerabilities", "Apache_Subversion"),
    ("Apache Maven Custom Repositories", "Apache_Maven"),
    ("Apache Struts Security Update", "Apache_Struts"),
    
    # Oracle variants (should be sub-categorized)
    ("Oracle Database Security Update", "Oracle_Database"),
    ("Oracle Java SE Multiple Vulnerabilities", "Oracle_Java_SE"),
    ("Oracle Java Runtime Environment Update", "Oracle_Java_Runtime"),
    ("Oracle VirtualBox Vulnerability", "Oracle_Virtualization"),
    
    # Python variants (should consolidate)
    ("Python Multiple Vulnerabilities", "Python_Runtime"),
    ("Python Parsing Vulnerability", "Python_Runtime"),
    ("Python Improper Input Validation", "Python_Runtime"),
    ("Microsoft Visual Studio Code Python Extension RCE", "Visual_Studio_Code_Python_Extension"),
    
    # Git variants (should consolidate)
    ("Git Arbitrary Code Execution", "Git_Version_Control"),
    ("Git Multiple Security Vulnerabilities", "Git_Version_Control"),
    ("Docker Engine Git Vulnerability", "Docker_Engine"),
    
    # Microsoft Teams (should consolidate)
    ("Microsoft Teams Heap Buffer Overflow", "Microsoft_Teams"),
    ("Microsoft Teams Remote Code Execution", "Microsoft_Teams"),
    
    # Browsers (should consolidate)
    ("Google Chrome Browser Update", "Google_Chrome_Browser"),
    ("Mozilla Firefox Browser Security Update", "Mozilla_Firefox_Browser"),
    
    # Java (non-Oracle)
    ("Java Runtime Environment Update", "Java_Runtime_Environment"),
    
    # Cryptographic (should consolidate)
    ("SSL/TLS Certificate Vulnerability", "Cryptographic_Components"),
    ("OpenSSL Security Update", "Cryptographic_Components"),
]

print("="*100)
print("IMPROVED GROUPING LOGIC - TEST RESULTS")
print("="*100)
print()

passed = 0
failed = 0

for title, expected in test_cases:
    result = extract_vulnerability_pattern(title)
    status = "✅ PASS" if result == expected else "❌ FAIL"
    
    if result == expected:
        passed += 1
    else:
        failed += 1
    
    print(f"{status}")
    print(f"  Title:    {title}")
    print(f"  Expected: {expected}")
    print(f"  Got:      {result}")
    print()

print("="*100)
print(f"\nTEST SUMMARY: {passed} passed, {failed} failed out of {len(test_cases)} tests")
print("="*100)

if failed == 0:
    print("\n✅ All tests passed! Grouping logic is working correctly.")
else:
    print(f"\n⚠️  {failed} test(s) failed. Review the logic for these cases.")

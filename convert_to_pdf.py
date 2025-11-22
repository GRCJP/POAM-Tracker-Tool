#!/usr/bin/env python3
"""
Quick script to convert HTML to PDF using weasyprint
"""
import subprocess
import sys

try:
    # Try to import weasyprint
    from weasyprint import HTML
    
    print("Converting HTML to PDF...")
    HTML('DEPENDENCY_SECURITY_ANALYSIS.html').write_pdf('DEPENDENCY_SECURITY_ANALYSIS.pdf')
    print("✅ PDF created successfully: DEPENDENCY_SECURITY_ANALYSIS.pdf")
    
except ImportError:
    print("Installing weasyprint...")
    subprocess.run([sys.executable, '-m', 'pip', 'install', 'weasyprint'], check=True)
    
    # Try again after installation
    from weasyprint import HTML
    print("Converting HTML to PDF...")
    HTML('DEPENDENCY_SECURITY_ANALYSIS.html').write_pdf('DEPENDENCY_SECURITY_ANALYSIS.pdf')
    print("✅ PDF created successfully: DEPENDENCY_SECURITY_ANALYSIS.pdf")

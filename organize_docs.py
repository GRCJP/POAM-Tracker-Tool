#!/usr/bin/env python3
"""
Documentation Organization Script
Consolidates and organizes all documentation files
"""

from pathlib import Path
import shutil
from datetime import datetime

# Current/Active Documentation (keep in /docs)
CURRENT_DOCS = {
    # Core Documentation
    "README.md": "docs/README.md",
    "ARCHITECTURE.md": "docs/ARCHITECTURE.md",
    "QUICK_START.md": "docs/QUICK_START.md",
    "HOW_TO_LAUNCH.md": "docs/HOW_TO_LAUNCH.md",
    
    # Feature Documentation
    "docs/CANONICAL_KEY_SYSTEM.md": "docs/CANONICAL_KEY_SYSTEM.md",  # Already in docs
    "FEATURE_COMPARISON.md": "docs/FEATURE_COMPARISON.md",
    "UI_REDESIGN.md": "docs/UI_REDESIGN.md",
    "DASHBOARD_FEATURES.md": "docs/DASHBOARD_FEATURES.md",
    
    # Technical Documentation
    "CLEANUP_COMPLETE.md": "docs/CLEANUP_COMPLETE.md",
    "FINAL_STATUS.md": "docs/FINAL_STATUS.md",
    "POC_ASSIGNMENT_STATUS.md": "docs/POC_ASSIGNMENT_STATUS.md",
    "SEVERITY_LOGIC_FIX.md": "docs/SEVERITY_LOGIC_FIX.md",
    
    # Deployment & Security
    "AWS_DEPLOYMENT_GUIDE.md": "docs/AWS_DEPLOYMENT_GUIDE.md",
    "SECURITY_ANALYSIS_OWASP.md": "docs/SECURITY_ANALYSIS_OWASP.md",
    "DEPENDENCY_SECURITY_ANALYSIS.md": "docs/DEPENDENCY_SECURITY_ANALYSIS.md",
    
    # User Guides
    "RESET_GUIDE.md": "docs/RESET_GUIDE.md",
    "OVERDUE_REVIEW_WORKFLOW.md": "docs/OVERDUE_REVIEW_WORKFLOW.md",
    "RISK_ACCEPTANCE_IMPLEMENTATION.md": "docs/RISK_ACCEPTANCE_IMPLEMENTATION.md",
}

# Archive Documentation (move to /docs/archive)
ARCHIVE_DOCS = [
    # Old Status/Progress Files
    "CURRENT_STATUS.md",
    "PROGRESS_UPDATE.md",
    "FIXES_APPLIED.md",
    "CLEANUP_SUMMARY.md",
    "CODE_AUDIT_PLAN.md",
    "VERIFICATION_TEST.md",
    
    # Implementation Summaries (historical)
    "IMPLEMENTATION_SUMMARY_NOV4_2025.md",
    "SESSION_SUMMARY_20251007.md",
    "INTEGRATION_COMPLETE.md",
    "BEFORE_AFTER_COMPARISON.md",
    
    # Old Deployment Docs
    "AWS_DEPLOYMENT_SUMMARY.md",
    "LAUNCH_OPTIONS.md",
    "LAUNCHER_FIX.md",
    
    # Old Feature Docs
    "GROUPING_ANALYSIS.md",
    "GROUPING_IMPROVEMENTS_SUMMARY.md",
    "WEB_FIX_PLAN.md",
    "POC_DROPDOWN_UPDATE.md",
    "PRIVACY_UPDATE.md",
    
    # Old Security Docs
    "SECURITY_FIXES_APPLIED.md",
    "SECURITY_FIXES_IMPLEMENTATION.md",
    
    # Old Issues
    "CRITICAL_ISSUES.md",
    "DATA_STORAGE.md",
    "CREDENTIALS.md",
]

def organize_documentation():
    """Organize all documentation files"""
    print("=" * 70)
    print("DOCUMENTATION ORGANIZATION")
    print("=" * 70)
    print()
    
    # Create directories
    Path("docs").mkdir(exist_ok=True)
    Path("docs/archive").mkdir(exist_ok=True)
    
    moved_current = 0
    moved_archive = 0
    
    # Move current documentation
    print("📁 Moving Current Documentation to /docs...")
    print("-" * 70)
    for source, dest in CURRENT_DOCS.items():
        source_path = Path(source)
        dest_path = Path(dest)
        
        if source_path.exists():
            # Create parent directory if needed
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Move file
            if source_path != dest_path:
                shutil.move(str(source_path), str(dest_path))
                print(f"✅ {source} → {dest}")
                moved_current += 1
            else:
                print(f"⏭️  {source} (already in place)")
        else:
            print(f"⚠️  {source} (not found)")
    
    print()
    print("📦 Archiving Old Documentation to /docs/archive...")
    print("-" * 70)
    
    # Archive old documentation
    for filename in ARCHIVE_DOCS:
        source_path = Path(filename)
        if source_path.exists():
            dest_path = Path("docs/archive") / filename
            shutil.move(str(source_path), str(dest_path))
            print(f"📦 {filename} → docs/archive/")
            moved_archive += 1
        else:
            print(f"⚠️  {filename} (not found)")
    
    print()
    print("=" * 70)
    print("ORGANIZATION COMPLETE")
    print("=" * 70)
    print(f"✅ Moved {moved_current} current docs to /docs")
    print(f"📦 Archived {moved_archive} old docs to /docs/archive")
    print()

def create_index():
    """Create documentation index"""
    print("📝 Creating Documentation Index...")
    
    index_content = """# POA&M Tool - Documentation Index

## Quick Links

### Getting Started
- [Quick Start Guide](QUICK_START.md) - Get up and running in 5 minutes
- [How to Launch](HOW_TO_LAUNCH.md) - Launch instructions for web and GUI tools
- [README](README.md) - Project overview

### Core Documentation
- [Architecture](ARCHITECTURE.md) - Complete system architecture and code organization
- [Canonical Key System](CANONICAL_KEY_SYSTEM.md) - Vulnerability grouping logic
- [Feature Comparison](FEATURE_COMPARISON.md) - Web vs GUI tool features

### User Guides
- [Reset Guide](RESET_GUIDE.md) - How to reset the application
- [Overdue Review Workflow](OVERDUE_REVIEW_WORKFLOW.md) - Managing overdue POA&Ms
- [Risk Acceptance](RISK_ACCEPTANCE_IMPLEMENTATION.md) - Risk acceptance workflow

### Technical Documentation
- [Cleanup Complete](CLEANUP_COMPLETE.md) - Code cleanup summary (Nov 5, 2025)
- [Final Status](FINAL_STATUS.md) - Current implementation status
- [POC Assignment](POC_ASSIGNMENT_STATUS.md) - POC assignment logic
- [Severity Logic Fix](SEVERITY_LOGIC_FIX.md) - Severity calculation improvements
- [UI Redesign](UI_REDESIGN.md) - Web interface improvements

### Deployment & Security
- [AWS Deployment Guide](AWS_DEPLOYMENT_GUIDE.md) - Deploy to AWS
- [OWASP Security Analysis](SECURITY_ANALYSIS_OWASP.md) - Security assessment
- [Dependency Security](DEPENDENCY_SECURITY_ANALYSIS.md) - Dependency vulnerabilities

### Features
- [Dashboard Features](DASHBOARD_FEATURES.md) - Dashboard capabilities

---

## Documentation Structure

```
docs/
├── README.md                           # Project overview
├── INDEX.md                            # This file
├── QUICK_START.md                      # Getting started
├── ARCHITECTURE.md                     # System architecture
├── CANONICAL_KEY_SYSTEM.md             # Vulnerability grouping
├── FEATURE_COMPARISON.md               # Feature comparison
├── UI_REDESIGN.md                      # UI improvements
├── CLEANUP_COMPLETE.md                 # Code cleanup (Nov 5)
├── FINAL_STATUS.md                     # Current status
├── POC_ASSIGNMENT_STATUS.md            # POC logic
├── SEVERITY_LOGIC_FIX.md               # Severity improvements
├── HOW_TO_LAUNCH.md                    # Launch guide
├── RESET_GUIDE.md                      # Reset instructions
├── OVERDUE_REVIEW_WORKFLOW.md          # Overdue workflow
├── RISK_ACCEPTANCE_IMPLEMENTATION.md   # Risk acceptance
├── AWS_DEPLOYMENT_GUIDE.md             # AWS deployment
├── SECURITY_ANALYSIS_OWASP.md          # Security analysis
├── DEPENDENCY_SECURITY_ANALYSIS.md     # Dependencies
├── DASHBOARD_FEATURES.md               # Dashboard features
└── archive/                            # Historical documentation
    ├── CURRENT_STATUS.md               # Old status files
    ├── PROGRESS_UPDATE.md
    ├── FIXES_APPLIED.md
    ├── IMPLEMENTATION_SUMMARY_NOV4_2025.md
    └── ... (other historical docs)
```

---

## Recent Updates

### November 5, 2025
- ✅ Code cleanup complete - removed legacy files
- ✅ UI redesign - added POC column, edit modal with tabs
- ✅ Severity logic fix - counts all vulnerability instances
- ✅ POC assignment logic - pattern matching for 30+ OS types
- ✅ Documentation organized and archived

### November 4, 2025
- ✅ Canonical key system implemented
- ✅ Web interface fixes (asset counts, titles, status)
- ✅ Edit functionality with dropdowns

### October 2025
- ✅ Risk acceptance workflow
- ✅ Overdue review process
- ✅ Dashboard improvements

---

## For Developers

### Code Structure
See [ARCHITECTURE.md](ARCHITECTURE.md) for complete code organization.

### Active Code Files
- `core/original_processor.py` - Main processing (1,919 lines)
- `core/poam_builder.py` - POA&M creation (664 lines)
- `core/grouping_helpers.py` - OS/POC logic (486 lines)
- `core/canon.py` - Canonical keys (483 lines)
- `webapp/app.py` - Flask API (932 lines)

### No Legacy Code
All backup files removed, no duplicate functions, clean architecture.

---

## Archive

Historical documentation is available in [archive/](archive/) for reference.

---

**Last Updated**: November 5, 2025
**Status**: ✅ Production Ready
"""
    
    with open("docs/INDEX.md", "w") as f:
        f.write(index_content)
    
    print("✅ Created docs/INDEX.md")
    print()

if __name__ == "__main__":
    organize_documentation()
    create_index()
    
    print("=" * 70)
    print("📚 DOCUMENTATION ORGANIZED")
    print("=" * 70)
    print()
    print("📂 Structure:")
    print("   docs/")
    print("   ├── INDEX.md          (documentation index)")
    print("   ├── README.md         (project overview)")
    print("   ├── QUICK_START.md    (getting started)")
    print("   ├── ARCHITECTURE.md   (system design)")
    print("   ├── ... (current docs)")
    print("   └── archive/          (historical docs)")
    print()
    print("✅ All current documentation in /docs")
    print("📦 All historical documentation in /docs/archive")
    print()

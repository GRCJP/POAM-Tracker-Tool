# POA&M Tool - Documentation Index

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

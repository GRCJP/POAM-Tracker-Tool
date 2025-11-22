# POA&M Tool - Current Architecture

## ✅ CLEANED UP - Nov 5, 2025

### Removed Files
- ❌ `core/original_processor_baseline_20251007_0659.py` (backup)
- ❌ `core/original_processor_baseline_20251007_0706.py` (backup)
- ❌ `core/original_processor_BEFORE_FIX.py` (backup)

### Active Code - No Duplicates ✅

---

## Application Structure

### 1. Web Application (Primary)
**Entry Point**: `webapp/app.py`

**Flow**:
```
User uploads CSV
  ↓
Flask API: /api/upload
  ↓
core/original_processor.process_csv_to_poam_canonical()
  ↓
Processes with canonical key system
  ↓
Generates Excel + JSON summary
  ↓
Returns to web UI
  ↓
Vue.js displays POA&Ms
```

### 2. Local GUI Tool (Reference)
**Entry Point**: `gui_tool.py`

**Flow**:
```
User selects CSV via Tkinter
  ↓
Calls same core/original_processor functions
  ↓
Displays results in GUI
```

**Status**: Maintained for reference, uses same core modules

---

## Core Modules (Shared by Both Tools)

### 1. `core/original_processor.py` (1,919 lines)
**Purpose**: Main processing engine

**Key Functions**:
- `process_csv_to_poam_canonical()` - **PRIMARY ENTRY POINT** for web app
- `process_csv_to_poam()` - Legacy entry point (still used by GUI)
- `build_poam_dataframe()` - Creates POA&M DataFrame
- `_build_summary_data()` - Generates summary JSON for web UI

**Dependencies**:
- `core/poam_builder` - POA&M row building
- `core/grouping_helpers` - OS normalization, POC assignment
- `core/canon` - Canonical key system
- `core/config` - Configuration values

**Data Flow**:
```
CSV Input
  ↓
Parse & group by canonical key
  ↓
Build POA&M rows (via poam_builder)
  ↓
Generate Excel report
  ↓
Generate JSON summary (for web)
  ↓
Save baseline snapshot
```

### 2. `core/poam_builder.py` (664 lines)
**Purpose**: POA&M row construction logic

**Key Functions**:
- `build_poam_row()` - Creates single POA&M row
- `determine_group_severity()` - Calculates group severity (Critical/High/Moderate/Low)
- `calculate_sla_due_date()` - Calculates due dates based on severity
- `match_baseline_canonical()` - Matches against previous baseline

**Logic**:
- Sequential POA&M IDs (FECCI-001, 002, 003...)
- Status determination (Overdue, Ongoing, Completed)
- POC assignment based on OS
- Control family mapping

### 3. `core/grouping_helpers.py` (486 lines)
**Purpose**: OS normalization and POC assignment

**Key Functions**:
- `normalize_operating_system()` - Normalizes OS strings
- `assign_poc_by_os()` - Assigns POC based on OS pattern matching
- `get_consolidated_os_list()` - Consolidates OS from multiple assets
- `determine_application_group()` - Groups by application

**POC Assignment**:
- Pattern matching on 30+ OS types
- Handles multi-OS strings: "Amazon Linux (2); Windows Server (3)"
- Priority-based matching (Windows Server before Windows)

### 4. `core/canon.py` (483 lines)
**Purpose**: Canonical key system for vulnerability grouping

**Key Functions**:
- `make_canonical_key()` - Creates canonical key from product/CVE/version
- `templated_title()` - Generates human-readable title
- `extract_cve_qid()` - Extracts vulnerability IDs
- `parse_version()` - Parses version strings

**Canonical Key Format**:
```
Product::Primary_ID::Required_Version
Examples:
  OpenSSH::CVE-2023-48795::n/a
  Apache::CVE-2025-48988::9.0
  Windows::CVE-2024-38163::n/a
```

### 5. `core/config.py` (243 lines)
**Purpose**: Configuration and constants

**Key Values**:
- `SYSTEM_CODE` = "FECCI"
- `SLA_DAYS` - Days before scan finding becomes POA&M
- `POAM_REMEDIATION_DAYS` - Days to remediate POA&M
- `POC_ASSIGNMENTS` - OS to POC mapping (30+ patterns)
- `POC_DROPDOWN_OPTIONS` - Available POCs for dropdown
- `STATUS_DEFINITIONS` - Status types and meanings

### 6. `core/validators.py` (290 lines)
**Purpose**: Data validation and safety checks

**Key Functions**:
- `safe_get_value()` - Safe dictionary access
- `validate_group_data()` - Validates group structure
- `validate_date()` - Date validation

---

## Web Application Details

### Frontend: `webapp/templates/index.html`
**Framework**: Vue.js 3

**Features**:
- POA&M table with pagination
- Quick view dropdown (Description, POC, Due Date, Solution)
- Edit modal with 3 tabs (Edit, Scan Details, Assets)
- POC column between Vulnerability and Severity
- Real-time filtering and search

**Data Flow**:
```
Load summary JSON
  ↓
Parse POA&Ms into Vue data
  ↓
Display in table
  ↓
User clicks Edit
  ↓
Modal opens with tabs
  ↓
Save changes via API
  ↓
Update summary JSON
```

### Backend: `webapp/app.py`
**Framework**: Flask

**Key Endpoints**:
- `POST /api/upload` - Upload and process CSV
- `GET /api/summary/<timestamp>` - Get summary JSON
- `PUT /api/poams/<id>` - Update POA&M
- `POST /api/poams/bulk-update` - Bulk update
- `GET /api/config` - Get POC/status dropdown options
- `GET /api/jobs` - Get processing jobs

---

## Data Formats

### 1. Excel Report (POAM_*.xlsx)
**Sheets**:
- POA&M - Main POA&M list
- Summary - High-level metrics
- Change Log - Baseline comparison
- Asset Detail - (planned, not yet implemented)

### 2. JSON Summary (summary_*.json)
**Structure**:
```json
{
  "timestamp": "2025-11-05 10:43:14",
  "total_poams": 149,
  "poams": [
    {
      "finding_id": "FECCI-001-2025",
      "vulnerability_name": "OpenSSH Command Injection",
      "risk_level": "Moderate",
      "status": "Overdue - Needs Review",
      "affected_assets": 142,
      "scheduled_completion": "01/04/2026",
      "poc": "Linux Systems Administrator",
      "operating_system": "Amazon Linux (2); Windows Server (3)",
      "mitigation": "Apply vendor patches...",
      "finding_description": "Vulnerability allows...",
      "assets": [
        {
          "asset_name": "HOST-ABC123",
          "asset_ip": "10.0.1.5",
          "os": "Amazon Linux"
        }
      ]
    }
  ]
}
```

### 3. Baseline Snapshot (snapshot_*.json)
**Purpose**: Track POA&M changes over time

**Structure**:
```json
{
  "canonical_key": {
    "vulnerabilities": [...],
    "assets": [...],
    "severity_counts": {"Critical": 0, "High": 0, "Moderate": 5, "Low": 0},
    "first_detected": "2025-10-01",
    "last_detected": "2025-11-05"
  }
}
```

---

## Processing Logic

### Canonical Key Grouping
1. Extract product, CVE/QID, version from vulnerability title
2. Create canonical key: `Product::ID::Version`
3. Group all vulnerabilities with same key
4. Count severity across all instances
5. Determine group severity (highest or majority)
6. Assign POC based on OS
7. Create single POA&M for the group

### Severity Determination
```
If ANY Critical → Group is Critical
If ANY High (no Critical) → Group is High
Otherwise → Majority of Moderate/Low
```

### POC Assignment
```
Get consolidated OS list from group
  ↓
Take first OS (highest count)
  ↓
Remove count indicators: "(3)"
  ↓
Pattern match against POC_ASSIGNMENTS
  ↓
Return matching POC or "System Administrator"
```

### Status Logic
```
Calculate POA&M due date (first_detected + SLA + remediation days)
  ↓
If today > due_date + 30 days → "Overdue - Needs Review"
If today > due_date → "Delayed / Expired"
Otherwise → "Ongoing / In Process"
```

---

## Testing Checklist

### Core Processing
- [x] CSV upload works
- [x] Canonical key grouping works
- [x] Sequential POA&M IDs (FECCI-001, 002, 003...)
- [x] Asset counts correct (142, 46, 127, etc.)
- [x] Vulnerability titles descriptive (no "UNKNOWN")
- [x] Severity logic works (counts all instances)
- [ ] POC assignment works (needs OS data in scan)

### Web UI
- [x] Table displays with POC column
- [x] Quick view dropdown shows 4 fields
- [x] Edit modal opens with 3 tabs
- [x] POC dropdown has 7 options
- [x] Status dropdown has 6 options
- [x] Save changes works
- [x] Pagination works
- [x] Filtering works

### Excel Export
- [x] POA&M sheet generated
- [x] Change Log sheet generated
- [ ] Summary sheet (has error)
- [ ] Asset Detail sheet (not implemented)

---

## Known Issues

### 1. POC Assignment ⚠️
**Issue**: All POA&Ms show "System Administrator"
**Cause**: Scan CSV has no OS column (pivoted format)
**Solutions**:
- Option A: Manual assignment via Edit modal ✅ (current)
- Option B: Get Qualys export with OS column 📋 (recommended)
- Option C: Smart defaults by product 🔄 (can implement)

### 2. Excel Summary Sheet ⚠️
**Issue**: Summary sheet has error
**Cause**: POC column issue in summary generation
**Status**: Low priority (POA&M sheet works)

### 3. Asset Detail Sheet ❌
**Issue**: Not implemented
**Status**: Future enhancement

---

## Deployment

### Web Application
```bash
cd /Users/jleepe/repo/POAM Tool
./launch_poam.sh
# Opens: http://localhost:5001
```

### Local GUI Tool
```bash
python gui_tool.py
```

---

## File Organization

```
POAM Tool/
├── core/                      # Shared processing logic
│   ├── original_processor.py  # Main processor (1,919 lines)
│   ├── poam_builder.py        # POA&M building (664 lines)
│   ├── grouping_helpers.py    # OS/POC logic (486 lines)
│   ├── canon.py               # Canonical keys (483 lines)
│   ├── config.py              # Configuration (243 lines)
│   └── validators.py          # Validation (290 lines)
├── webapp/                    # Web application
│   ├── app.py                 # Flask API (932 lines)
│   ├── templates/
│   │   └── index.html         # Vue.js UI (2,182 lines)
│   ├── static/                # CSS, JS, images
│   └── uploads/               # Uploaded CSV files
├── reports/                   # Generated reports
│   ├── POAM_*.xlsx            # Excel reports
│   ├── summary_*.json         # JSON summaries
│   └── baselines/             # Baseline snapshots
├── gui_tool.py                # Local GUI (reference)
└── launch_poam.sh             # Web app launcher

Total Active Code: ~7,000 lines
```

---

## Summary

### ✅ What's Clean
- No duplicate functions
- No backup files
- Single source of truth for each function
- Clear separation: core (processing) vs webapp (UI)
- Both tools use same core modules

### ✅ What's Working
- Web upload → process → display
- Canonical key grouping
- Sequential POA&M IDs
- Asset counts
- Vulnerability titles
- Severity logic
- Edit functionality
- POC dropdown (manual assignment)

### ⚠️ What Needs Attention
- POC auto-assignment (needs OS data)
- Excel Summary sheet error
- Asset Detail sheet (not implemented)

### 📝 Maintenance Notes
- Keep `gui_tool.py` as reference only
- All new features go in web application
- Core modules shared by both tools
- Test both tools after core changes

---

**Last Updated**: 2025-11-05 10:43 AM
**Status**: ✅ CLEANED & DOCUMENTED
**Next Review**: After major feature additions

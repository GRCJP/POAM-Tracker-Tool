# Phase 2 Complete: Schema Mapper & Canonical Grouping

## What Was Implemented

### 1. Schema Mapping System

**File:** `core/original_processor.py`

**New Configuration:**
```python
SCHEMA_MAPPINGS = {
    'asset_name': ['dns', 'hostname', 'host', 'asset_name', ...],
    'asset_ip': ['ip', 'ip_address', 'ipaddress', ...],
    'title': ['title', 'vulnerability', 'vuln_title', ...],
    'qid': ['qid', 'qualys_id', 'vuln_id', ...],
    'cve': ['cve', 'cve_id', 'cve_ids', ...],
    'severity': ['severity', 'risk', 'priority', ...],
    # ... and more
}
```

**New Function:** `map_csv_schema(df, csv_filename)`
- Deterministically maps CSV columns to standard schema
- **BLOCKER** error if no asset column found (stops processing)
- **WARNING** for missing optional columns
- Logs all mappings for transparency
- Adds QA entries for issues

**Integration:** Added to `read_csv()` function
- Automatically applies schema mapping after CSV load
- Stores column map in `src_map['_column_map']` for later use
- Raises ValueError on BLOCKER errors

### 2. Canonical Key Grouping

**New Function:** `group_by_canonical_key(df, column_map)`

**What It Does:**
- Groups vulnerabilities by `product::primary_id::version`
- Extracts CVE/QID/Plugin IDs from titles and descriptions
- Normalizes product names using alias map
- Extracts version requirements (major.minor only)
- Generates templated titles for display
- Preserves raw scanner titles as evidence
- Deduplicates assets within groups
- Tracks severity counts, dates, operating systems

**Key Features:**
- **Stable Identity:** Same vulnerability = same canonical key across scans
- **Version Aware:** Groups by major.minor, not patch versions
- **QA Integration:** Emits warnings for low-signal titles (no CVE/QID)
- **Evidence Preservation:** Keeps all raw titles and asset details
- **Asset Deduplication:** Counts each asset once per vulnerability

**Old Function:** `group_vulnerabilities_by_os_and_title_pattern()`
- Marked as **DEPRECATED**
- Kept for backward compatibility
- Will be removed in future version
- Comment explains why it's deprecated

### 3. QA Report Integration

**Global Variable:** `QA_REPORT = []`
- Collects QA issues during processing
- Used by `qa_emit()` helper function
- Will be exported to `qa_report.csv` in Phase 4

**QA Entries Added:**
- `ASSET_MISSING` (BLOCKER) - No asset column found
- `COLUMN_MISSING` (WARNING) - Optional column missing
- `TITLE_LOW_SIGNAL` (WARNING) - No CVE/QID extracted

## How It Works

### Example Flow

**Input CSV:**
```csv
IP,DNS,Title,Severity,QID,CVE,First Detected,Last Detected
10.0.1.5,web-01,Chrome 120.0.1 Multiple Vulnerabilities,High,38643,CVE-2024-12345,2024-10-15,2024-11-04
10.0.1.6,web-02,Chrome 120.0.2 Multiple Vulnerabilities,High,38643,CVE-2024-12345,2024-10-20,2024-11-04
```

**Step 1: Schema Mapping**
```python
column_map = {
    'asset_ip': 'IP',
    'asset_name': 'DNS',
    'title': 'Title',
    'severity': 'Severity',
    'qid': 'QID',
    'cve': 'CVE',
    'first_detected': 'First Detected',
    'last_detected': 'Last Detected'
}
```

**Step 2: Canonical Key Generation**
```python
Row 1:
  title = "Chrome 120.0.1 Multiple Vulnerabilities"
  cve = "CVE-2024-12345"
  
  product = normalize_product("Chrome 120.0.1...") → "Chrome"
  primary_ids = extract_primary_ids(title, "") → ["CVE-2024-12345"]
  required_version = extract_required_version(title) → "120.0"
  
  canonical_key = "Chrome::CVE-2024-12345::120.0"
  templated_title = "Chrome CVE-2024-12345 (requires ≥120.0)"

Row 2:
  title = "Chrome 120.0.2 Multiple Vulnerabilities"
  cve = "CVE-2024-12345"
  
  canonical_key = "Chrome::CVE-2024-12345::120.0"  # SAME!
  (grouped with Row 1)
```

**Step 3: Grouping Output**
```python
{
  "Chrome::CVE-2024-12345::120.0": {
    "canonical_key": "Chrome::CVE-2024-12345::120.0",
    "templated_title": "Chrome CVE-2024-12345 (requires ≥120.0)",
    "product": "Chrome",
    "primary_ids": ["CVE-2024-12345"],
    "required_version": "120.0",
    "asset_count": 2,
    "assets": [
      {"asset_name": "web-01", "asset_ip": "10.0.1.5", ...},
      {"asset_name": "web-02", "asset_ip": "10.0.1.6", ...}
    ],
    "severity_counts": {"High": 2},
    "first_detected": "2024-10-15",
    "last_detected": "2024-11-04",
    "raw_titles": [
      "Chrome 120.0.1 Multiple Vulnerabilities",
      "Chrome 120.0.2 Multiple Vulnerabilities"
    ]
  }
}
```

## Benefits Achieved

### 1. Scanner Agnostic
✅ Works with Qualys, Wiz, Nessus, Tenable  
✅ Automatically maps different column names  
✅ BLOCKER error prevents bad data from propagating  

### 2. Stable Grouping
✅ Same vulnerability = same key across scans  
✅ Version updates don't create duplicates  
✅ Patch versions (120.0.1 → 120.0.2) group together  

### 3. Quality Assurance
✅ Catches missing columns early  
✅ Warns about low-signal titles  
✅ Logs all mappings for audit  

### 4. Evidence Preservation
✅ Raw scanner titles preserved  
✅ All asset details retained  
✅ Multiple CVEs tracked  

## Testing

**Test the schema mapper:**
```bash
cd "POAM Tool"
python3 -c "
from core.original_processor import map_csv_schema
import pandas as pd

# Test with Qualys-style columns
df = pd.DataFrame(columns=['IP', 'DNS', 'Title', 'QID', 'Severity'])
column_map = map_csv_schema(df, 'test.csv')
print('Qualys mapping:', column_map)

# Test with Wiz-style columns
df2 = pd.DataFrame(columns=['Resource', 'Finding', 'CVE', 'Risk'])
column_map2 = map_csv_schema(df2, 'test2.csv')
print('Wiz mapping:', column_map2)
"
```

**Test canonical key generation:**
```bash
cd "POAM Tool"
python3 core/canon.py
# Runs built-in test suite
```

## Integration Points

### Modified Functions

**`read_csv(path)`**
- Now calls `map_csv_schema()` after loading CSV
- Stores column map in `src_map['_column_map']`
- Raises ValueError on BLOCKER errors

### New Functions

**`map_csv_schema(df, csv_filename)`**
- Maps CSV columns to standard schema
- Validates asset columns present
- Emits QA warnings/errors

**`group_by_canonical_key(df, column_map)`**
- New grouping function using canonical keys
- Replaces `group_vulnerabilities_by_os_and_title_pattern()`
- Uses schema-mapped column names

### Deprecated Functions

**`group_vulnerabilities_by_os_and_title_pattern(df)`**
- Marked DEPRECATED
- Still functional for backward compatibility
- Will be removed after migration complete

## Next Steps (Phase 3)

**Enhanced Status Determination:**
- Implement reopen detection
- Add zero-asset auto-close logic
- Add version consolidation
- Update baseline matching to use canonical keys

**Files to Modify:**
- `core/poam_builder.py` - Update `determine_status()`
- `core/original_processor.py` - Update `build_poam_dataframe()`
- `core/original_processor.py` - Update `save_snapshot()` to store canonical keys

## Backward Compatibility

**Preserved:**
- Old grouping function still works
- Existing CSV formats supported
- Column name normalization unchanged
- Baseline file format extended (not broken)

**New:**
- Schema mapping layer (transparent to old code)
- Canonical key grouping (opt-in via function call)
- QA report collection (doesn't affect old flow)

## Configuration

**To add new scanner support:**

Edit `SCHEMA_MAPPINGS` in `core/original_processor.py`:
```python
SCHEMA_MAPPINGS = {
    'asset_name': ['dns', 'hostname', 'NEW_SCANNER_ASSET_COL'],
    'asset_ip': ['ip', 'ip_address', 'NEW_SCANNER_IP_COL'],
    # ... add more mappings
}
```

**To add product aliases:**

Edit `PRODUCT_ALIASES` in `core/canon.py`:
```python
PRODUCT_ALIASES = {
    "new product name": "Canonical Name",
    # ... add more aliases
}
```

## Status

✅ **Phase 2 Complete**

**Implemented:**
- Schema mapping system
- Canonical key grouping
- QA report integration
- Product normalization
- CVE/QID extraction
- Version extraction
- Templated title generation

**Ready for Phase 3:**
- Enhanced status determination
- Baseline matching with canonical keys
- Version consolidation
- Reopen detection

---

*Phase 2 completed: 2024-11-04*

# Canonical Key System - POA&M Analysis Logic

## Executive Summary

The Canonical Key System replaces unstable title-based grouping with stable, version-aware vulnerability identification. This ensures accurate tracking across scans, prevents duplicates, and provides actionable QA outputs.

---

## The Problem We're Solving

### Current System Issues

**Issue 1: Unstable Identity**
```
Scan 1: "Chrome 120.0.1 Multiple Vulnerabilities" → POA&M #1
Scan 2: "Chrome 120.0.2 Multiple Vulnerabilities" → POA&M #2 (DUPLICATE!)
```
Result: False duplicates, split asset counts, false closures

**Issue 2: No Version Awareness**
```
Apache 2.4.50 (vulnerable to CVE-2024-1234)
Apache 2.4.51 (still vulnerable to CVE-2024-1234)
Apache 2.4.52 (still vulnerable to CVE-2024-1234)
```
Result: 3 separate POA&Ms for the same CVE

**Issue 3: Lost History**
```
Week 1: Vulnerability found → POA&M created
Week 2: Patched → POA&M closed
Week 3: Patch rolled back → NEW POA&M created (history lost!)
```
Result: Can't track regressions or reopens

**Issue 4: No Debugging Tools**
```
"Why did this POA&M duplicate?"
"Why did asset count change?"
"What happened between scans?"
```
Result: Manual investigation, guesswork, wasted time

---

## The Solution: Canonical Keys

### What is a Canonical Key?

A **canonical key** is a stable, unique identifier for a vulnerability based on:
1. **Product** (normalized, e.g., "Chrome", "Apache", "Windows")
2. **Primary ID** (CVE first, else QID/Plugin ID)
3. **Required Version** (major.minor only, e.g., "120.0", "2.4")

**Format:** `product::primary_id::required_version`

**Examples:**
```
Chrome::CVE-2024-12345::120.0
Apache::CVE-2024-5678::2.4
Windows::CVE-2024-9999::10.0
Qualys::QID-38643::n/a
```

### Why This Works

**Stability:** Keys don't change when patch versions update
```
"Chrome 120.0.1" → Chrome::CVE-2024-12345::120.0
"Chrome 120.0.2" → Chrome::CVE-2024-12345::120.0 (SAME KEY!)
```

**Version Awareness:** Can group by version ranges
```
Apache 2.4.50 → Apache::CVE-2024-1234::2.4
Apache 2.4.51 → Apache::CVE-2024-1234::2.4 (SAME KEY!)
Apache 2.5.0  → Apache::CVE-2024-1234::2.5 (DIFFERENT - major.minor changed)
```

**History Preservation:** Same key = same POA&M
```
Week 1: Chrome::CVE-2024-5678::121.0 → Created
Week 2: Not detected → Closed
Week 3: Detected again → REOPENED (same key, history preserved)
```

---

## How It Works: Step-by-Step

### Step 1: Schema Mapping

**Problem:** CSV columns vary by scanner (Qualys, Wiz, Nessus)

**Solution:** Deterministic mapping
```python
# Qualys format
"IP" → asset_ip
"DNS" → asset_name
"Title" → title
"QID" → qid

# Wiz format
"Resource" → asset_name
"Finding" → title
"CVE" → cve_id
```

**Rule:** If asset column cannot be mapped → BLOCKER error (stop processing)

### Step 2: Extract Components

For each vulnerability in the scan:

**A. Normalize Product**
```python
"Google Chrome 120.0.1" → "Chrome"
"Apache HTTP Server 2.4.50" → "Apache"
"Microsoft Windows 10" → "Windows"
```
Uses alias map:
```python
PRODUCT_ALIASES = {
    "Google Chrome": "Chrome",
    "Mozilla Firefox": "Firefox",
    "Apache HTTP Server": "Apache",
    "Microsoft Windows": "Windows",
    # ... etc
}
```

**B. Extract Primary ID**
```python
# Priority: CVE > QID > Plugin ID
Title: "Chrome Multiple Vulnerabilities (CVE-2024-12345, CVE-2024-12346)"
Description: "Affects Chrome 120.x. See CVE-2024-12345 for details."

→ Primary ID: "CVE-2024-12345" (first CVE found)
```

**C. Extract Required Version**
```python
Title: "Apache 2.4.x Multiple Vulnerabilities"
Description: "Affects versions 2.4.0 through 2.4.52. Upgrade to 2.4.53."

→ Required Version: "2.4" (major.minor only)
```

**D. Build Canonical Key**
```python
product = "Apache"
primary_id = "CVE-2024-1234"
required_version = "2.4"

canonical_key = f"{product}::{primary_id}::{required_version}"
# Result: "Apache::CVE-2024-1234::2.4"
```

### Step 3: Aggregate Assets

Group all scan rows with the same canonical key:
```python
{
  "Apache::CVE-2024-1234::2.4": {
    "assets": [
      {"name": "web-server-01", "ip": "10.0.1.5", "version": "2.4.50"},
      {"name": "web-server-02", "ip": "10.0.1.6", "version": "2.4.51"},
      {"name": "web-server-03", "ip": "10.0.1.7", "version": "2.4.52"}
    ],
    "asset_count": 3,
    "highest_severity": "High",
    "first_detected": "2024-10-15",
    "last_detected": "2024-11-04"
  }
}
```

### Step 4: Generate Templated Title

**Purpose:** Human-readable display (not used for grouping)

**Format:** `{product} {primary_id} (requires ≥{version})`

**Examples:**
```
"Chrome CVE-2024-12345 (requires ≥120.0)"
"Apache CVE-2024-5678 (requires ≥2.4.53)"
"Windows CVE-2024-9999 (requires ≥10.0.19045)"
```

**Note:** Raw scanner titles are preserved as evidence, not used for identity.

---

## Baseline Matching Logic

### Strict Match (Primary)

**Rule:** Canonical keys must be identical
```python
baseline_key = "Chrome::CVE-2024-12345::120.0"
scan_key     = "Chrome::CVE-2024-12345::120.0"

if baseline_key == scan_key:
    # MATCH - update existing POA&M
```

### Soft Match (Fallback)

**Rule:** Same product + primary_id, version differs only at patch level

**Example:**
```python
baseline_key = "Apache::CVE-2024-1234::2.4"  # version 2.4.50
scan_key     = "Apache::CVE-2024-1234::2.4"  # version 2.4.52

# Major.minor match (2.4 == 2.4) → SOFT MATCH
# Consolidate to stricter version (2.4.52)
# Update canonical key and templated title
```

**When to consolidate:**
- Same product and primary_id
- Version differs only at patch level (major.minor same)
- Asset overlap ≥90%

**Action:** Merge into single POA&M with stricter version requirement

---

## Status Determination Rules

### Rule 1: New Vulnerability
```
Condition: canonical_key NOT in baseline
Status: "Ongoing / In Process"
Change Type: "Created (new)"
```

### Rule 2: Existing Vulnerability (Active)
```
Condition: canonical_key in baseline AND detected in scan
Status: "Ongoing / In Process"
Change Type: "Updated"
```

### Rule 3: Past Due Date
```
Condition: due_date < today AND still detected
Status: "Delayed (Old)"
Change Type: "Status change (overdue)"
```

### Rule 4: Risk Accepted (Persistent)
```
Condition: baseline status = "Risk Accepted"
Status: "Risk Accepted" (unchanged)
Change Type: "No change"
```

### Rule 5: Vulnerability Resolved
```
Condition: canonical_key in baseline BUT NOT in scan
Status: "Completed"
Change Type: "Closed"
Completion Date: today
```

### Rule 6: Reopened Vulnerability
```
Condition: baseline status = "Completed" BUT detected in scan
Status: "Ongoing / In Process"
Change Type: "Reopened"
Note: "Previously closed on {date}, reopened on {today}"
```

### Rule 7: Auto-Close (Zero Assets)
```
Condition: Open POA&M with 0 assets for N consecutive scans (default N=3)
Status: "Completed" (auto-proposed)
Change Type: "Auto-closed (zero assets)"
Note: "No affected assets for {N} scans"
```

---

## Output Files

### 1. poam_candidates.csv

**Purpose:** All grouped vulnerabilities ready for POA&M creation

**Columns:**
```csv
canonical_key,product,primary_id,required_version,asset_count,templated_title,severity,first_detected,last_detected
Chrome::CVE-2024-12345::120.0,Chrome,CVE-2024-12345,120.0,15,"Chrome CVE-2024-12345 (requires ≥120.0)",High,2024-10-15,2024-11-04
Apache::CVE-2024-5678::2.4,Apache,CVE-2024-5678,2.4,8,"Apache CVE-2024-5678 (requires ≥2.4.53)",Critical,2024-09-20,2024-11-04
```

**Use:** Review before creating POA&Ms, validate grouping logic

### 2. poam_actions.csv

**Purpose:** What changed between baseline and current scan

**Columns:**
```csv
action,poam_id,canonical_key,templated_title,assets_added,assets_removed,reason,details
CREATE_POAM,NEW,Chrome::CVE-2024-9999::122.0,"Chrome CVE-2024-9999 (requires ≥122.0)",10,0,New vulnerability detected,"First seen 2024-11-04"
UPDATE_POAM,FECCI-001-2025,Apache::CVE-2024-1234::2.4,"Apache CVE-2024-1234 (requires ≥2.4.53)",3,2,Asset changes,"Added: web-03,web-04,web-05; Removed: web-01,web-02"
CLOSE_POAM,FECCI-042-2025,Windows::CVE-2024-5555::10.0,"Windows CVE-2024-5555 (requires ≥10.0.19045)",0,10,Zero assets for 3 scans,"Last detected 2024-10-15"
NOOP,FECCI-100-2025,Linux::CVE-2024-7777::5.4,"Linux CVE-2024-7777 (requires ≥5.4.0)",0,0,No changes,"Asset count stable at 5"
```

**Use:** Apply changes to dashboard, audit trail for compliance

### 3. qa_report.csv

**Purpose:** Quality assurance, catch errors before they propagate

**Columns:**
```csv
type,severity,detail,linked_key,linked_poam_id,recommendation
STATUS_MISMATCH,WARNING,"Closed in baseline but present in scan",Chrome::CVE-2024-1234::120.0,FECCI-010-2025,"Review reopen logic"
ASSET_MISSING,BLOCKER,"Column 'IP Address' not found in CSV",scan_20241104.csv,,"Fix CSV schema mapping"
DUPLICATE_BUCKETS,INFO,"Same CVE with overlapping assets",Apache::CVE-2024-5678,,"Consider consolidating"
TITLE_LOW_SIGNAL,WARNING,"Could not extract CVE from title",Row 42: 'Unknown vulnerability',,"Manual review needed"
VERSION_MISMATCH,INFO,"Version changed from 2.4.50 to 2.4.52",Apache::CVE-2024-1234::2.4,FECCI-005-2025,"Normal patch progression"
```

**Severity Levels:**
- **BLOCKER:** Stop processing, must fix
- **WARNING:** Review recommended, may indicate issue
- **INFO:** Informational, no action required

**Use:** Review before saving baseline, catch mapping/logic errors

---

## Operator Workflow

### Step-by-Step Process

**1. Drop scan CSV into input folder**
```bash
cp latest_qualys_scan.csv "POAM Tool/webapp/uploads/"
```

**2. Run the tool (web interface or CLI)**
```bash
# Web: Upload via dashboard
# CLI: python3 core/original_processor.py latest_qualys_scan.csv
```

**3. Review QA Report**
```bash
# Open: reports/qa_report_TIMESTAMP.csv
# Look for BLOCKER errors first
# Fix any schema mapping issues
```

**4. Review POA&M Actions**
```bash
# Open: reports/poam_actions_TIMESTAMP.csv
# Verify CREATE/UPDATE/CLOSE actions make sense
# Check asset deltas for anomalies
```

**5. Sanity Check Top Vulnerabilities**
```bash
# Open: reports/poam_candidates_TIMESTAMP.csv
# Sort by asset_count descending
# Verify top 10 look reasonable
```

**6. Apply to Dashboard**
```bash
# Use bulk actions in web interface
# Or manually update based on poam_actions.csv
```

**7. Save Baseline**
```bash
# Only after QA checks pass
# This becomes the reference for next scan
```

---

## Real-World Examples

### Example 1: Chrome Version Progression

**Scan 1 (Nov 1):**
```
Title: "Chrome 120.0.1 Multiple Vulnerabilities"
CVE: CVE-2024-12345
Assets: 15 servers

→ Key: Chrome::CVE-2024-12345::120.0
→ POA&M: "Chrome CVE-2024-12345 (requires ≥120.0)"
→ Status: "Ongoing / In Process" (NEW)
```

**Scan 2 (Nov 15):**
```
Title: "Chrome 120.0.2 Multiple Vulnerabilities"
CVE: CVE-2024-12345
Assets: 15 servers (same)

→ Key: Chrome::CVE-2024-12345::120.0 (SAME!)
→ Action: UPDATE_POAM (version 120.0.1 → 120.0.2)
→ Status: "Ongoing / In Process" (UNCHANGED)
→ Note: "Version updated, no new assets"
```

**Scan 3 (Dec 1):**
```
Title: "Chrome 121.0.0 Multiple Vulnerabilities"
CVE: CVE-2024-12345
Assets: 15 servers

→ Key: Chrome::CVE-2024-12345::121.0 (DIFFERENT - major.minor changed)
→ Action: CREATE_POAM (new version bucket)
→ Old POA&M: "Completed" (120.x no longer detected)
→ New POA&M: "Ongoing / In Process" (121.x detected)
```

### Example 2: Apache Consolidation

**Scan 1:**
```
Server A: Apache 2.4.50 (CVE-2024-1234)
Server B: Apache 2.4.51 (CVE-2024-1234)
Server C: Apache 2.4.52 (CVE-2024-1234)

→ All get key: Apache::CVE-2024-1234::2.4
→ Single POA&M: "Apache CVE-2024-1234 (requires ≥2.4.53)"
→ Asset count: 3
→ Version details preserved in asset list
```

### Example 3: Reopen Detection

**Week 1:**
```
Vulnerability: Windows CVE-2024-5555
Assets: 10 servers
→ POA&M created: FECCI-042-2025
→ Status: "Ongoing / In Process"
```

**Week 2:**
```
Vulnerability: Not detected (patched)
Assets: 0 servers
→ Action: CLOSE_POAM
→ Status: "Completed"
→ Completion Date: 2024-11-08
```

**Week 3:**
```
Vulnerability: Detected again! (patch rolled back)
Assets: 10 servers
→ Key matches: Windows::CVE-2024-5555::10.0
→ Action: UPDATE_POAM (reopen)
→ Status: "Ongoing / In Process"
→ Note: "Previously closed on 2024-11-08, reopened on 2024-11-15"
→ QA Report: STATUS_MISMATCH warning
```

### Example 4: Zero-Asset Auto-Close

**Week 1:**
```
Assets: 50 servers
Status: "Ongoing / In Process"
```

**Week 2:**
```
Assets: 30 servers (patching in progress)
Status: "Ongoing / In Process"
```

**Week 3:**
```
Assets: 5 servers
Status: "Ongoing / In Process"
```

**Week 4:**
```
Assets: 0 servers (grace period starts)
Status: "Ongoing / In Process"
Zero-asset count: 1
```

**Week 5:**
```
Assets: 0 servers
Status: "Ongoing / In Process"
Zero-asset count: 2
```

**Week 6:**
```
Assets: 0 servers (threshold reached)
Status: "Completed" (auto-proposed)
Zero-asset count: 3
Action: CLOSE_POAM (reason: "Zero assets for 3 scans")
QA Report: INFO - "Auto-close proposed for FECCI-XXX-2025"
```

---

## Benefits Summary

### For Security Analysts

✅ **Accurate Tracking:** No more duplicate POA&Ms  
✅ **Version Awareness:** See version progression clearly  
✅ **Reopen Detection:** Track regressions automatically  
✅ **Auto-Cleanup:** Zero-asset POA&Ms close automatically  
✅ **Clear Actions:** Know exactly what changed  

### For Compliance

✅ **Audit Trail:** Every change documented in poam_actions.csv  
✅ **History Preservation:** Reopens tracked, not lost  
✅ **QA Reports:** Catch errors before they become findings  
✅ **Reproducible:** Same input = same output  

### For Management

✅ **Accurate Metrics:** Asset counts don't split across duplicates  
✅ **Trend Analysis:** Version progression visible  
✅ **Efficiency:** Less manual cleanup, more automation  
✅ **Transparency:** QA reports show data quality  

---

## Technical Details

### Canonical Key Format

```
Format: {product}::{primary_id}::{required_version}

Components:
- product: Normalized product name (no version, no vendor prefix)
- primary_id: CVE (preferred) or QID/Plugin ID
- required_version: Major.minor only (e.g., "120.0", "2.4", "10.0")

Special Cases:
- No version info: use "n/a" (e.g., "Qualys::QID-38643::n/a")
- Multiple CVEs: use first CVE found
- No CVE: use QID or Plugin ID
```

### Version Comparison Logic

```python
def versions_match_at_major_minor(v1, v2):
    """
    Compare versions at major.minor granularity
    
    Examples:
    - "2.4.50" vs "2.4.51" → True (same major.minor)
    - "2.4.50" vs "2.5.0" → False (different minor)
    - "120.0.1" vs "120.0.2" → True (same major.minor)
    - "120.0" vs "121.0" → False (different major)
    """
    parts1 = v1.split('.')[:2]  # Take first 2 parts
    parts2 = v2.split('.')[:2]
    return parts1 == parts2
```

### Product Normalization

```python
PRODUCT_ALIASES = {
    # Browsers
    "Google Chrome": "Chrome",
    "Mozilla Firefox": "Firefox",
    "Microsoft Edge": "Edge",
    
    # Web Servers
    "Apache HTTP Server": "Apache",
    "nginx": "Nginx",
    "Microsoft IIS": "IIS",
    
    # Operating Systems
    "Microsoft Windows": "Windows",
    "Red Hat Enterprise Linux": "RHEL",
    "Ubuntu Linux": "Ubuntu",
    
    # Databases
    "MySQL": "MySQL",
    "PostgreSQL": "PostgreSQL",
    "Microsoft SQL Server": "MSSQL",
    
    # Add more as needed...
}
```

### CVE Extraction Regex

```python
import re

CVE_PATTERN = r'CVE-\d{4}-\d{4,7}'

def extract_cves(text):
    """Extract all CVEs from text, return sorted list"""
    cves = re.findall(CVE_PATTERN, text, re.IGNORECASE)
    return sorted(set(cve.upper() for cve in cves))

# Example:
text = "Chrome vulnerability (CVE-2024-12345, CVE-2024-12346)"
cves = extract_cves(text)
# Result: ['CVE-2024-12345', 'CVE-2024-12346']
primary_id = cves[0] if cves else None
# Result: 'CVE-2024-12345'
```

---

## Configuration Options

### Tunable Parameters

```python
# Grace period for zero-asset auto-close
ZERO_ASSET_THRESHOLD = 3  # Number of consecutive scans

# Asset overlap threshold for consolidation
CONSOLIDATION_OVERLAP_THRESHOLD = 0.90  # 90%

# Version comparison granularity
VERSION_GRANULARITY = "major.minor"  # Options: "major", "major.minor", "major.minor.patch"

# QA report severity levels
QA_BLOCKER_STOPS_PROCESSING = True  # Stop on BLOCKER errors
QA_WARNING_REQUIRES_REVIEW = False  # Continue but flag for review
```

---

## Migration from Current System

### Backward Compatibility

**Preserved:**
- Excel report format (same columns)
- Baseline file location (reports/baselines/)
- Summary JSON format (extended with new fields)
- Web dashboard display

**New Fields Added:**
- `canonical_key` (in summary JSON and baseline)
- `templated_title` (for display)
- `required_version` (extracted version requirement)
- `zero_asset_count` (for auto-close tracking)

**Migration Steps:**
1. First scan with new system creates canonical keys for all POA&Ms
2. Subsequent scans use canonical keys for matching
3. Old POA&Ms without canonical keys get keys assigned on first match
4. No data loss, gradual migration

---

## Glossary

**Canonical Key:** Stable, unique identifier for a vulnerability (product::primary_id::version)

**Primary ID:** The main identifier for a vulnerability (CVE preferred, else QID/Plugin)

**Required Version:** The version range affected by the vulnerability (major.minor granularity)

**Templated Title:** Human-readable display title generated from canonical components

**Soft Match:** Matching based on product+ID when versions differ only at patch level

**Zero-Asset Threshold:** Number of consecutive scans with 0 assets before auto-close

**QA Report:** Quality assurance output showing potential issues or anomalies

**POA&M Actions:** Log of CREATE/UPDATE/CLOSE/NOOP decisions between scans

---

## FAQ

**Q: What if a CVE can't be extracted?**  
A: Use QID or Plugin ID as primary_id. Format: `product::QID-12345::version`

**Q: What if no version info is available?**  
A: Use "n/a" as required_version. Format: `product::CVE-2024-1234::n/a`

**Q: How do I handle multiple CVEs in one finding?**  
A: Use the first CVE as primary_id. Others are preserved in evidence/description.

**Q: What if asset columns vary by scanner?**  
A: Schema mapper handles this. Add new mappings to `SCHEMA_MAPPINGS` dict.

**Q: Can I customize the auto-close threshold?**  
A: Yes, set `ZERO_ASSET_THRESHOLD` in config (default: 3 scans).

**Q: What happens to old POA&Ms without canonical keys?**  
A: First scan assigns keys based on best-effort matching. Review QA report for accuracy.

**Q: How do I debug grouping issues?**  
A: Check `poam_candidates.csv` and `qa_report.csv`. Look for DUPLICATE_BUCKETS warnings.

**Q: Can I override auto-generated keys?**  
A: Not recommended. If needed, edit baseline JSON manually (advanced users only).

---

## Support & Troubleshooting

**Common Issues:**

1. **BLOCKER: Asset column not found**
   - Solution: Add mapping to `SCHEMA_MAPPINGS` in `core/original_processor.py`

2. **Duplicate POA&Ms still appearing**
   - Check: Are CVEs being extracted correctly? Review `poam_candidates.csv`
   - Check: Are products normalized? Review `PRODUCT_ALIASES`

3. **POA&M not reopening**
   - Check: Is canonical key matching? Compare baseline vs scan keys
   - Check: Status in baseline (must be "Completed" to reopen)

4. **Asset count mismatch**
   - Check: `poam_actions.csv` for asset deltas
   - Check: `qa_report.csv` for ASSET_MISSING warnings

5. **Version consolidation not working**
   - Check: Are versions at same major.minor? (2.4.50 vs 2.4.51 = yes, 2.4 vs 2.5 = no)
   - Check: Asset overlap ≥90%?

---

## Version History

**v2.0 (Canonical Key System) - 2024-11**
- Replaced title-based grouping with canonical keys
- Added version-aware consolidation
- Implemented reopen detection
- Added zero-asset auto-close
- Added QA reports and action logs

**v1.0 (Original System) - 2024-10**
- Title-based grouping
- Basic status tracking
- Excel report generation

---

## References

- CVE Numbering Authority: https://cve.mitre.org/
- Semantic Versioning: https://semver.org/
- POA&M Format: DoD 8510.01 (RMF)

---

*Last Updated: 2024-11-04*  
*Author: POA&M Tool Development Team*

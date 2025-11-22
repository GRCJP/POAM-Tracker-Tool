# URGENT FIXES NEEDED - November 5, 2025

## Critical Issues Identified

### 1. ❌ Edit Modal Fields Not Populating
**Problem**: When clicking Edit on a POA&M, ID and Vulnerability fields are blank until status is changed
**Root Cause**: Vue reactivity issue - data exists but doesn't render
**Status**: Attempted multiple fixes, still not working
**Next Step**: Need to debug in browser console to see actual data

### 2. ❌ All Severities Showing as "Moderate"
**Problem**: Test file has Critical and High, but all POA&Ms show Moderate
**Root Cause**: Severity normalization happens but gets overridden somewhere
**Code Fixed**: Line 714-719 in original_processor.py added normalize_severity()
**Status**: Fix applied but not tested with new scan
**Action Required**: Process test_simple.csv and verify severities

### 3. ❌ POC Not Auto-Assigned by OS
**Problem**: POC field not being populated based on operating system
**Root Cause**: Test CSV file doesn't have OS column
**Code Status**: POC assignment logic is correct in grouping_helpers.py
**Action Required**: Add OS column to test CSV or use real scan with OS data

### 4. ❌ SLA Dates All January 2026
**Problem**: All due dates showing 01/04/2026, nothing showing as due in 30 days
**Root Cause**: SLA calculation using first_detected date, but dates might be old
**Code Location**: poam_builder.py lines 540-570
**Action Required**: Check if first_detected dates are being read correctly

### 5. ❌ Mitigation Field Not Showing Milestones
**Problem**: Mitigation should show milestone plan, currently shows solution text
**Code Fixed**: Lines 2145-2146 in index.html to prioritize milestones
**Status**: Fix applied but needs testing

---

## Test File Analysis

### Current test_simple.csv:
```csv
QID,Title,Severity,CVE,CVE-Description,Asset Name,Asset IPV4,First Detected,Last Detected,Solution
90213,Apache HTTP Server,High,CVE-2023-25690,...,web-server-01,192.168.1.10,2024-09-20,2024-09-23,Update Apache
91234,Linux Kernel,Critical,CVE-2023-32233,...,db-server-01,192.168.1.20,2024-09-18,2024-09-23,Apply kernel update
92156,OpenSSL,High,CVE-2023-0464,...,app-server-01,192.168.1.30,2024-09-19,2024-09-23,Update OpenSSL
```

**Missing Columns**:
- Operating System (needed for POC assignment)
- DNS (optional)
- Asset Tags (optional)

**Date Issues**:
- First Detected: 2024-09-20 (46 days ago from Nov 5, 2025)
- This should trigger 30-day SLA for High severity
- But showing Jan 2026 instead

---

## Immediate Actions Needed

### Action 1: Fix Severity Mapping ✅ (Code Fixed, Needs Testing)
**File**: `core/original_processor.py` line 714-719
**Change**: Added `normalize_severity()` call before checking validity
**Test**: Upload test_simple.csv and verify Critical/High appear

### Action 2: Add OS Column to Test File
**File**: `test_simple.csv`
**Add Column**: Operating System
**Values**:
- web-server-01: "Red Hat Enterprise Linux 8"
- db-server-01: "Ubuntu 22.04"
- app-server-01: "Windows Server 2019"

### Action 3: Fix SLA Date Calculation
**File**: `core/poam_builder.py`
**Issue**: Lines 540-570 calculate due dates
**Problem**: Using old baseline dates or incorrect calculation
**Need to**: Review SLA_DAYS logic and date math

### Action 4: Debug Edit Modal
**File**: `webapp/templates/index.html`
**Method**: Open browser console, click Edit, check:
```javascript
console.log('POA&M data:', poam);
console.log('editingPoam:', this.editingPoam);
```
**Look for**: Are values actually there but not rendering?

### Action 5: Test Mitigation/Milestones
**After processing scan**: Check if Mitigation field shows:
1. Milestone plan (preferred)
2. Solution text (fallback)

---

## Quick Test Plan

1. **Add OS column to test_simple.csv**
2. **Process the scan** via web interface
3. **Check Dashboard**:
   - ✓ Do severities show Critical/High/Moderate correctly?
   - ✓ Are POCs assigned (Linux Admin, Windows Desktop Admin)?
   - ✓ Are due dates within 30 days for High/Critical?
4. **Click Edit on a POA&M**:
   - ✓ Do ID and Vulnerability fields populate immediately?
   - ✓ Does Mitigation show milestone plan?
5. **Check Console** for any errors

---

## Root Cause Analysis

### Severity Issue
**Hypothesis**: The normalize_severity() was being called AFTER the validity check
**Fix Applied**: Now normalizes BEFORE checking if valid
**Confidence**: High - this should fix it

### POC Issue  
**Hypothesis**: No OS data in scan file
**Fix Needed**: Add OS column to test file
**Confidence**: High - POC logic is correct

### SLA Date Issue
**Hypothesis**: Either:
1. First Detected dates are old (Sept 2024) causing extended timeline
2. Baseline logic is using wrong dates
3. SLA calculation is adding too many days

**Need to Debug**: Check actual SLA calculation in poam_builder.py

### Edit Modal Issue
**Hypothesis**: Vue is not detecting the data change
**Attempted Fixes**:
1. JSON.parse/stringify
2. Explicit String() conversion
3. v-if check for editingPoam
4. :key binding for re-render
**Status**: None worked yet
**Next**: Need browser console debugging

---

## Files Modified Today

1. `core/original_processor.py` - Severity normalization fix
2. `core/poam_builder.py` - Solution/mitigation fix, status consolidation
3. `webapp/templates/index.html` - Edit modal reactivity, mitigation mapping
4. `core/config.py` - Removed Delayed/Expired status
5. `webapp/app.py` - Create POA&M endpoint

---

## Priority Order

1. **HIGHEST**: Fix severity mapping (already done, needs test)
2. **HIGH**: Fix SLA dates (investigate calculation)
3. **HIGH**: Add OS to test file for POC assignment
4. **MEDIUM**: Fix edit modal fields (needs debugging)
5. **LOW**: Verify mitigation shows milestones

---

**Next Step**: Process test_simple.csv with OS column added and verify all issues.

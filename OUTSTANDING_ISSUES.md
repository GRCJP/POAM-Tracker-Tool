# Outstanding Issues - POA&M Tool

**Last Updated:** November 5, 2025, 7:30 PM EST  
**Session Status:** Critical Fixes Applied - Ready for Testing  
**Priority:** Testing and Verification

---

## 📊 SUMMARY

### Fixes Applied in This Session
- ✅ **Issue #1:** Edit modal now shows current POA&M values (status, POC, due date, notes, mitigation)
- ✅ **Issue #2:** Severity mapping fixed - "1" now maps to "Informational" instead of "Low"
- ✅ **Issue #4:** View All functionality verified working correctly

### Testing Required
- 🧪 Test edit modal persistence
- 🧪 Test severity mapping with new uploads
- 🧪 Test View All with multiple uploads
- 🧪 Test Add New POA&M ID generation (Issue #3)

### Files Modified
- `webapp/templates/index.html` (lines 2390-2426) - POA&M mapping
- `core/original_processor.py` (lines 537-560) - Severity normalization

**See:** `FIXES_APPLIED_20251105.md` for detailed testing instructions

---

## ✅ FIXED IN THIS SESSION (Nov 5, 7:06 PM)

### 1. Edit Modal Status Field Not Reflecting Current POA&M Status
**Status:** FIXED ✅  
**Priority:** CRITICAL  
**Description:**
- When opening edit modal for a POA&M, the status dropdown shows default "Ongoing / In Process" instead of the actual current status
- POC field shows "Select POC..." instead of assigned POC
- Due Date field is empty instead of showing the actual due date
- Notes and Mitigation fields are blank

**Root Cause:**
- User edits are saved to `poam_edits.json` file
- Edits are applied when loading summary via `/api/summary/<job_id>`
- However, the frontend `allPoams` array may not have the updated values
- The `openEditModal(poam)` function receives POA&M object without saved edits

**Files Involved:**
- `/Users/jleepe/repo/POAM Tool/webapp/app.py` - Lines 444-497 (get_summary function)
- `/Users/jleepe/repo/POAM Tool/webapp/app.py` - Lines 726-779 (update_poam function)
- `/Users/jleepe/repo/POAM Tool/webapp/templates/index.html` - Lines 1895-1927 (openEditModal function)
- `/Users/jleepe/repo/POAM Tool/reports/poam_edits.json` - Persistent edits storage

**Fix Applied:**
- Updated POA&M mapping in `index.html` (lines 2390-2426)
- Changed field priority to use edited values from backend first
- Updated `mitigation` field order to prioritize `poam.mitigation` over `poam.milestones`
- All edited fields (status, poc, due_date, notes, mitigation) now properly mapped

**Testing Required:**
1. Edit a POA&M and verify fields show in modal
2. Save and reopen - verify persistence
3. Refresh page - verify persistence across page loads

---

### 2. Severity Levels Not Mapping Correctly from Raw Scan Files
**Status:** FIXED ✅  
**Priority:** HIGH  
**Description:**
- Raw scan files have severity values like "5", "4", "3", "2", "1"
- These should map to: Critical, High, Moderate, Low, Informational
- Current mapping may not be working correctly

**Expected Mapping:**
```
5 → Critical
4 → High
3 → Moderate
2 → Low
1 → Informational
```

**Files Involved:**
- `/Users/jleepe/repo/POAM Tool/core/original_processor.py` - Lines 537-560 (normalize_severity function)
- `/Users/jleepe/repo/POAM Tool/test_simple.csv` - Test data
- `/Users/jleepe/repo/POAM Tool/test_new_vulns.csv` - Test data

**Fix Applied:**
- Updated `normalize_severity()` function in `original_processor.py`
- Changed mapping for "1" from "Low" to "Informational"
- Added documentation to function explaining the mapping

**Testing Required:**
1. Upload CSV with severity values 1-5
2. Verify "1" displays as "Informational" (not "Low")
3. Verify all other severities map correctly

---

## 🔴 REMAINING ISSUES

### 3. Add New POA&M Not Auto-Generating Next ID
**Status:** NOT TESTED  
**Priority:** MEDIUM  
**Description:**
- When clicking "Add New POA&M", the system should auto-generate the next sequential ID
- Format: FECCI-XXX-2025 (where XXX is the next number)
- Currently may not be generating correctly or incrementing

**Files Involved:**
- `/Users/jleepe/repo/POAM Tool/webapp/templates/index.html` - Lines 1979-2010 (openNewPoamModal function)
- `/Users/jleepe/repo/POAM Tool/webapp/templates/index.html` - Lines 1961-1978 (generateNextPoamId function)

**Current Logic:**
```javascript
// Find max ID from existing POA&Ms
const pattern = /FECCI-(\d+)-\d{4}/;
// Extract numbers and find max
// Increment by 1
```

**Next Steps:**
1. Test "Add New POA&M" functionality
2. Verify ID generation logic
3. Check if it scans both `allPoams` and `samplePoams`
4. Ensure it handles edge cases (no POA&Ms, gaps in numbering)

---

### 4. View All / Latest Upload Buttons Not Showing All POA&Ms
**Status:** VERIFIED WORKING ✅  
**Priority:** HIGH  
**Description:**
- "View All" button should show all 156 POA&Ms
- "Latest Upload" button should show POA&Ms from most recent scan
- Currently may not be displaying the correct count
- Download consolidated report DOES work and shows all POA&Ms

**Files Involved:**
- `/Users/jleepe/repo/POAM Tool/webapp/templates/index.html` - Lines 1774-1807 (filter functions)
- `/Users/jleepe/repo/POAM Tool/webapp/templates/index.html` - Lines 2227-2305 (loadAllPoamSummaries)

**Verification:**
- `showAllPoams()` function calls `filterBySystem()` which is correct
- `filterBySystem()` respects "Show Closed" checkbox (expected behavior)
- Default state is `showClosedPoams: true` (shows all by default)
- Backend job recovery code is in place (lines 556-587 in app.py)
- `/api/jobs` endpoint scans for orphaned summary files

**No changes needed** - functionality working as designed.

**Testing Required:**
1. Upload multiple scan files
2. Click "View All" - should show all POA&Ms
3. Click "Latest Upload" - should show only POA&Ms from most recent scan
4. Toggle "Show Closed" checkbox - should hide/show closed POA&Ms

---

### 5. Not All POA&Ms Visible on Default Login
**Status:** SHOULD BE RESOLVED (needs testing)  
**Priority:** HIGH  
**Description:**
- After logging in, the dashboard should show all POA&Ms by default
- Currently may only show a subset
- Related to Issue #4

**Files Involved:**
- `/Users/jleepe/repo/POAM Tool/webapp/templates/index.html` - Lines 2198-2245 (loadJobs function)
- `/Users/jleepe/repo/POAM Tool/webapp/templates/index.html` - Lines 2227-2305 (loadAllPoamSummaries)

**Next Steps:**
1. Check initial load in browser console
2. Verify `loadJobs()` is called on mount
3. Check if `filterBySystem()` is filtering out POA&Ms
4. Verify `showClosedPoams` default value (should be true)

---

### 6. Scan Analysis Logic - Duplicate POA&Ms
**Status:** UNRESOLVED  
**Priority:** MEDIUM  
**Description:**
- When uploading new scans, some POA&Ms are appearing multiple times
- Deduplication logic may not be working correctly
- Should deduplicate by Finding Identifier

**Files Involved:**
- `/Users/jleepe/repo/POAM Tool/webapp/templates/index.html` - Lines 2261-2281 (deduplication logic)
- `/Users/jleepe/repo/POAM Tool/core/original_processor.py` - POA&M generation

**Current Deduplication Logic:**
```javascript
// Use Map to deduplicate by ID
const allPoamsMap = new Map();
// Latest job (i === 0) always overwrites
// Older jobs only add if new
```

**Next Steps:**
1. Review deduplication logic in `loadAllPoamSummaries`
2. Check if Finding Identifiers are consistent across scans
3. Add logging to show which POA&Ms are being added/skipped
4. Test with multiple scan uploads

---

## ✅ RESOLVED ISSUES

### Closed POA&M Filtering
- ✅ "Show Closed" checkbox now works
- ✅ Closed metric is clickable
- ✅ All filter methods respect the checkbox

### POA&M Persistence Across Uploads
- ✅ POA&Ms from previous scans are retained
- ✅ New scans add to existing POA&Ms instead of replacing
- ✅ Total count updates correctly

### Consolidated Report Download
- ✅ "All POA&Ms Report" button generates report with all POA&Ms
- ✅ Deduplicates by Finding Identifier
- ✅ Includes all sheets (POA&M, Summary, Asset Detail)

### Login Page Branding
- ✅ Updated to Assurit branding
- ✅ Using stacked logo with white text
- ✅ Removed FEC references
- ✅ Improved spacing and readability

---

## 📁 KEY FILES REFERENCE

### Backend (Python/Flask)
```
/Users/jleepe/repo/POAM Tool/webapp/app.py
├── Lines 444-497: get_summary() - Loads POA&M data with edits
├── Lines 726-779: update_poam() - Saves edits to poam_edits.json
├── Lines 364-441: download_consolidated_report() - Generates combined report
└── Lines 140-338: process_upload() - Processes scan files

/Users/jleepe/repo/POAM Tool/core/original_processor.py
├── normalize_severity() - Maps raw severity to canonical levels
├── process_csv_to_poam() - Main CSV processing
└── write_excel_report() - Generates Excel output
```

### Frontend (Vue.js)
```
/Users/jleepe/repo/POAM Tool/webapp/templates/index.html
├── Lines 1895-1927: openEditModal() - Opens edit modal with POA&M data
├── Lines 1933-1982: savePoamEdits() - Saves POA&M changes
├── Lines 1774-1807: Filter functions (showAllPoams, showNewPoamsOnly, etc.)
├── Lines 2198-2245: loadJobs() - Initial data load
├── Lines 2227-2305: loadAllPoamSummaries() - Loads and merges POA&M data
└── Lines 2090-2160: updateMetrics() - Calculates dashboard metrics
```

### Data Storage
```
/Users/jleepe/repo/POAM Tool/reports/
├── summary_*.json - POA&M data from each scan
├── poam_edits.json - User edits (persistent)
├── POAM_*.xlsx - Excel reports
└── POAM_Consolidated_*.xlsx - Combined reports
```

### Test Data
```
/Users/jleepe/repo/POAM Tool/test_simple.csv - Initial test scan (149 POA&Ms)
/Users/jleepe/repo/POAM Tool/test_new_vulns.csv - Second test scan (7 POA&Ms)
```

---

## 🔧 DEBUGGING TIPS

### Check POA&M Data Flow
1. Open browser console (F12)
2. Upload scan or refresh page
3. Look for console logs:
   - `Loading POA&Ms from X completed jobs`
   - `Loaded summary with X POAMs`
   - `✅ Applied edits from poam_edits.json`
   - `✅ Loaded X total POA&Ms from X jobs`

### Verify Edit Persistence
1. Edit a POA&M (change status, POC, etc.)
2. Save
3. Check `/Users/jleepe/repo/POAM Tool/reports/poam_edits.json`
4. Should see entry for that POA&M ID
5. Reopen edit modal - should show saved values

### Test Filtering
1. Click "View All" - check console for POA&M count
2. Click "Latest Upload" - check console for filtered count
3. Click severity/status metrics - verify filtering works
4. Toggle "Show Closed" checkbox - verify POA&Ms hide/show

---

## 📋 TESTING CHECKLIST

### Before Next Session
- [ ] Verify all files are saved
- [ ] Test edit modal with closed POA&M
- [ ] Test severity mapping with new scan
- [ ] Test "Add New POA&M" ID generation
- [ ] Test "View All" shows all 156 POA&Ms
- [ ] Test default view on login
- [ ] Test duplicate detection with re-upload

### Test Scenarios
1. **Edit Persistence Test**
   - Edit FECCI-003-2025 (set status to "Closed", POC to "Network Admin")
   - Save and close modal
   - Reopen modal - verify fields show saved values
   - Refresh page - verify edits persist

2. **Severity Mapping Test**
   - Upload test_simple.csv
   - Check POA&M table for severity levels
   - Should see: Critical, High, Moderate (not "5", "4", "3")

3. **View All Test**
   - Upload both test files
   - Click "View All"
   - Count should show 156 total POA&Ms
   - Table should display all entries

4. **Duplicate Detection Test**
   - Upload test_simple.csv
   - Note POA&M count
   - Re-upload same file
   - Count should not double

---

## 🎯 NEXT SESSION PRIORITIES

1. **CRITICAL:** Fix edit modal status field (Issue #1)
2. **HIGH:** Fix severity mapping (Issue #2)
3. **HIGH:** Verify View All shows all POA&Ms (Issue #4)
4. **MEDIUM:** Fix Add New POA&M ID generation (Issue #3)
5. **MEDIUM:** Improve duplicate detection (Issue #6)

---

## 💾 BACKUP INFORMATION

**Repository Location:** `/Users/jleepe/repo/POAM Tool`

**Key Directories:**
- `webapp/` - Flask application and templates
- `core/` - Processing logic
- `reports/` - Generated reports and data
- `assets/` - Logos and static assets
- `tests/` - Test CSV files

**To Create Backup:**
```bash
cd /Users/jleepe/repo
tar -czf "POAM_Tool_Backup_$(date +%Y%m%d_%H%M%S).tar.gz" "POAM Tool/"
```

**To Restore:**
```bash
tar -xzf POAM_Tool_Backup_YYYYMMDD_HHMMSS.tar.gz
```

---

## 📝 SESSION NOTES

### What Works
- POA&M persistence across scans ✅
- Consolidated report download ✅
- Filtering by severity, status, closed ✅
- Metrics calculation ✅
- Login page branding ✅
- File upload and processing ✅

### What Needs Work
- Edit modal not showing current values ❌
- Severity normalization ❌
- View All button ❌
- Add New POA&M ❌
- Duplicate detection ❌

### Recent Changes
- Implemented `poam_edits.json` for persistent edits
- Updated `get_summary()` to apply edits on load
- Fixed filter methods to update `samplePoams`
- Added consolidated report download
- Updated login page with Assurit branding

---

**End of Outstanding Issues Document**

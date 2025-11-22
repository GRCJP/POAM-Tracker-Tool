# Web Tool Comprehensive Fix Plan

## Objective
Fix all critical issues in the web tool to match local tool functionality, test thoroughly before deployment.

## Critical Issues to Fix

### 1. Asset Counts (CRITICAL)
**Problem**: Showing 0 assets for all POA&Ms
**Fix**: Extract asset details from groups and include in summary JSON
**Files**: `core/original_processor.py` (summary JSON generation)
**Test**: Verify asset counts match actual affected systems

### 2. POA&M Detail Modal (CRITICAL)
**Problem**: Cannot click POA&M to view details
**Fix**: Add modal popup with all POA&M fields and asset list
**Files**: `webapp/templates/index.html` (add modal HTML + JavaScript)
**Test**: Click POA&M, verify all fields display, verify asset list shows

### 3. Vulnerability Titles (CRITICAL)
**Problem**: Many showing "Product UNKNOWN"
**Fix**: Improve title extraction from Title/QID/CVE columns in scan
**Files**: `core/original_processor.py` (title building logic)
**Test**: Verify descriptive titles for all POA&Ms

### 4. Status Logic (CRITICAL)
**Problem**: Status not calculating correctly (all same status)
**Fix**: Verify due date calculation and status determination
**Files**: `core/poam_builder.py` (status logic)
**Test**: Verify statuses match due dates (Ongoing, Delayed, Overdue)

### 5. Edit Functionality (HIGH)
**Problem**: Cannot edit POA&M fields
**Fix**: Add edit modal with save functionality
**Files**: `webapp/app.py` (API endpoints), `webapp/templates/index.html` (edit modal)
**Test**: Edit status, POC, dates, notes - verify saves to Excel

### 6. POC Dropdown (HIGH)
**Problem**: No POC selection dropdown
**Fix**: Add POC dropdown in edit modal
**Files**: `webapp/templates/index.html` (dropdown from config)
**Test**: Select POC from dropdown, verify saves

### 7. Manual POA&M Creation (HIGH)
**Problem**: Cannot add new POA&M manually
**Fix**: Add "New POA&M" button and form
**Files**: `webapp/app.py` (API), `webapp/templates/index.html` (form)
**Test**: Create new POA&M, verify appears in list with next sequential ID

### 8. Excel Export (HIGH)
**Problem**: Export not including all sheets
**Fix**: Ensure Excel has POA&M, Summary, Asset Detail, Change Log sheets
**Files**: `core/original_processor.py` (write_excel_report)
**Test**: Export Excel, verify all 4 sheets present with correct data

## Implementation Order

### Phase 1: Data Fixes (1-2 hours)
1. Fix asset counts in summary JSON
2. Fix vulnerability titles
3. Fix status logic
4. Test: Upload scan, verify data correct

### Phase 2: Display Fixes (1 hour)
5. Add POA&M detail modal
6. Show asset details in modal
7. Test: Click POA&M, verify all data shows

### Phase 3: Edit Features (1-2 hours)
8. Add edit modal
9. Add POC dropdown
10. Add status dropdown
11. Add date pickers
12. Add save functionality
13. Test: Edit POA&M, verify saves

### Phase 4: Management Features (1 hour)
14. Add manual POA&M creation
15. Add bulk actions
16. Test: Create POA&M, bulk update

### Phase 5: Export (30 min)
17. Fix Excel export with all sheets
18. Test: Export, verify all sheets

## Testing Checklist

Before marking as "ready", verify:

- [ ] Upload scan file successfully
- [ ] POA&Ms display with correct counts
- [ ] Asset counts show actual numbers (not 0)
- [ ] Vulnerability titles are descriptive (not UNKNOWN)
- [ ] Statuses calculated correctly (Ongoing/Delayed/Overdue)
- [ ] Click POA&M opens detail modal
- [ ] Modal shows all POA&M fields
- [ ] Modal shows asset list with IPs/names
- [ ] Edit button opens edit modal
- [ ] POC dropdown shows options from config
- [ ] Status dropdown works
- [ ] Date picker works
- [ ] Save changes persists to Excel
- [ ] Create new POA&M works
- [ ] New POA&M gets next sequential ID
- [ ] Bulk actions work
- [ ] Export Excel includes all 4 sheets
- [ ] Pagination works
- [ ] Filtering works
- [ ] Sequential IDs maintained (001, 002, 003...)

## Estimated Time
**Total**: 5-6 hours of focused work
**Approach**: Fix all, test all, then deploy

## Status
- [ ] Phase 1: Data Fixes
- [ ] Phase 2: Display Fixes
- [ ] Phase 3: Edit Features
- [ ] Phase 4: Management Features
- [ ] Phase 5: Export
- [ ] Full Testing Complete
- [ ] Ready for Production

---

**Next Step**: Execute Phase 1 (Data Fixes) and test before moving forward.

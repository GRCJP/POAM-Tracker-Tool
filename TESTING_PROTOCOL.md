# Testing Protocol - POA&M Tool

**CRITICAL:** All fixes must be tested before claiming they work.

---

## Test Workflow #1: Edit Modal Data Display

### Setup
1. Ensure server is running
2. Login to application
3. Have POA&Ms loaded from scan

### Test Steps
1. **Identify test POA&M in table:**
   - Note the POA&M ID (e.g., FECCI-002-2025)
   - Note the Status shown in table (e.g., "Ongoing / In Process")
   - Note the POC shown in table (e.g., "System Administrator")
   - Note the Due Date shown in table (e.g., "2025-11-20")

2. **Click Edit button**
   - Modal should open
   - Wait for modal to fully render

3. **Verify Edit tab fields:**
   - [ ] POA&M ID field shows correct ID (read-only)
   - [ ] Vulnerability field shows correct name (read-only)
   - [ ] Status dropdown shows correct status (NOT "Ongoing / In Process" if it should be different)
   - [ ] POC dropdown shows correct POC (NOT "Select POC...")
   - [ ] Due Date shows correct date (NOT "mm/dd/yyyy")
   - [ ] Notes shows any existing notes
   - [ ] Mitigation shows milestone/mitigation text

4. **Check browser console:**
   - [ ] Look for "✅ Set status to: [value]"
   - [ ] Look for "✅ Set POC to: [value]"
   - [ ] Look for "✅ Set date to: [value]"
   - [ ] Verify values match what's in the table

### Expected Results
- ✅ All fields populate with correct data from table
- ✅ Dropdowns show selected values, not defaults
- ✅ Console shows successful value setting

### Failure Criteria
- ❌ Any field shows default/placeholder instead of actual value
- ❌ Console shows errors
- ❌ Values don't match table data

---

## Test Workflow #2: POA&M Persistence Across Uploads

### Setup
1. Start with clean state (delete all jobs/reports if needed)
2. Have two test CSV files ready:
   - test_simple.csv (149 POA&Ms)
   - test_new_vulns.csv (7 POA&Ms, some duplicates)

### Test Steps

#### Phase 1: First Upload
1. **Upload test_simple.csv**
2. **Wait for processing to complete**
3. **Verify dashboard:**
   - [ ] Total POA&M count shows 149
   - [ ] Table shows 149 POA&Ms
   - [ ] Metrics update correctly

#### Phase 2: Second Upload
1. **Upload test_new_vulns.csv**
2. **Wait for processing to complete**
3. **Check browser console for logs:**
   - [ ] "Loading POA&Ms from 2 completed jobs"
   - [ ] "Job 0: Found 7 POA&Ms"
   - [ ] "Job 1: Found 149 POA&Ms"
   - [ ] "Adding POA&M from older job: [IDs]"
   - [ ] "Total POA&Ms in map after job 1: 156" (or actual total)

4. **Verify dashboard after upload:**
   - [ ] Total POA&M count shows 156 (or correct total)
   - [ ] Table shows all POA&Ms (not just 7 new ones)
   - [ ] "View All" button works
   - [ ] "Latest Upload" button shows 7 POA&Ms
   - [ ] Metrics reflect all POA&Ms

5. **Test filtering:**
   - [ ] Click "Latest Upload" - shows only new POA&Ms
   - [ ] Click "View All" - shows all 156 POA&Ms
   - [ ] Click severity filters - works correctly
   - [ ] Click status filters - works correctly

### Expected Results
- ✅ Total count increases from 149 to 156
- ✅ Old POA&Ms are retained
- ✅ New POA&Ms are added
- ✅ Duplicates are handled correctly
- ✅ All filtering works

### Failure Criteria
- ❌ Total count doesn't increase
- ❌ Old POA&Ms disappear
- ❌ Only new POA&Ms show after upload
- ❌ Filters don't work

---

## Test Workflow #3: Edit and Save POA&M

### Setup
1. Have POA&Ms loaded
2. Identify a test POA&M to edit

### Test Steps

#### Phase 1: Edit POA&M
1. **Click Edit on POA&M**
2. **Verify fields populate (see Workflow #1)**
3. **Make changes:**
   - Change Status to "Completed"
   - Change POC to different value
   - Add notes: "Test edit"
   - Update Due Date
4. **Click Save**
5. **Verify success message**

#### Phase 2: Verify Changes Persist
1. **Close modal**
2. **Check table:**
   - [ ] Status shows "Completed"
   - [ ] POC shows new value
   - [ ] Due Date shows new value

3. **Reopen edit modal:**
   - [ ] Status dropdown shows "Completed"
   - [ ] POC dropdown shows new value
   - [ ] Due Date shows new value
   - [ ] Notes show "Test edit"

4. **Refresh browser (F5)**
5. **Reopen edit modal:**
   - [ ] All changes still there

6. **Check console for:**
   - [ ] "✅ Set status to: Completed"
   - [ ] "✅ Set POC to: [new value]"

### Expected Results
- ✅ Changes save successfully
- ✅ Changes persist in table
- ✅ Changes persist in edit modal
- ✅ Changes persist after page refresh

### Failure Criteria
- ❌ Changes don't save
- ❌ Changes revert after closing modal
- ❌ Changes lost after page refresh

---

## Test Workflow #4: Closed POA&M Locking

### Setup
1. Have a POA&M with status "Completed" or "Closed"

### Test Steps

#### Phase 1: Verify Locking
1. **Click Edit on closed POA&M**
2. **Verify warning banner:**
   - [ ] Yellow warning shows "POA&M is Closed"
   - [ ] Message explains how to reopen

3. **Verify field states:**
   - [ ] Status dropdown is ENABLED
   - [ ] POC dropdown is DISABLED (grayed out)
   - [ ] Due Date is DISABLED (grayed out)
   - [ ] Notes is DISABLED (grayed out)
   - [ ] Mitigation is DISABLED (grayed out)

4. **Verify values display:**
   - [ ] All fields show correct values (not defaults)
   - [ ] Disabled fields are readable

#### Phase 2: Reopen POA&M
1. **Change Status to "Ongoing / In Process"**
2. **Verify fields unlock:**
   - [ ] Warning banner disappears
   - [ ] POC dropdown becomes enabled
   - [ ] Due Date becomes enabled
   - [ ] Notes becomes enabled
   - [ ] Mitigation becomes enabled

3. **Make changes and save**
4. **Verify changes persist**

### Expected Results
- ✅ Closed POA&Ms show warning
- ✅ Fields are locked except Status
- ✅ Values are visible but not editable
- ✅ Changing status unlocks fields
- ✅ Can edit after reopening

### Failure Criteria
- ❌ No warning for closed POA&Ms
- ❌ Fields are editable when closed
- ❌ Fields don't unlock after status change
- ❌ Values don't display

---

## Test Workflow #5: Consolidated Report Download

### Setup
1. Have multiple scans uploaded (e.g., 2 scans)
2. Total POA&Ms should be > 100

### Test Steps
1. **Click "All POA&Ms Report" button**
2. **Wait for download**
3. **Open Excel file**
4. **Verify POA&M sheet:**
   - [ ] Contains all POA&Ms from all scans
   - [ ] No duplicates (check Finding Identifier column)
   - [ ] Count matches dashboard total

5. **Verify data quality:**
   - [ ] All columns populated
   - [ ] Dates formatted correctly
   - [ ] Severities correct
   - [ ] POCs assigned

### Expected Results
- ✅ File downloads successfully
- ✅ Contains all POA&Ms
- ✅ No duplicates
- ✅ Data is complete and accurate

### Failure Criteria
- ❌ Download fails
- ❌ File contains only latest scan
- ❌ Duplicates present
- ❌ Missing data

---

## Regression Testing Checklist

After ANY code change, verify:

- [ ] Login works
- [ ] File upload works
- [ ] POA&Ms load and display
- [ ] Edit modal opens
- [ ] Edit modal shows correct data
- [ ] Save works
- [ ] Filters work (View All, Latest Upload, Severity, Status)
- [ ] Metrics update correctly
- [ ] Reports download
- [ ] Multiple uploads merge correctly
- [ ] Page refresh doesn't lose data

---

## Console Debugging

Always check browser console (F12) for:
1. Errors (red text)
2. Expected log messages
3. Data values in logs
4. Network errors (Network tab)

---

## Known Issues to Watch For

1. **Vue Reactivity:** `v-model` on `<select>` doesn't always work
2. **Timing:** Modal may render before data is set
3. **Data Merging:** Latest job may overwrite old data
4. **Filtering:** Default view may show only new POA&Ms

---

**RULE:** Do not claim a fix works until ALL relevant test workflows pass.

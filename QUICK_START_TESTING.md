# Quick Start - Testing POAM Tool Fixes

**Date:** November 5, 2025, 7:30 PM EST  
**Status:** Ready for Testing

---

## 🚀 Quick Start

### 1. Start the Server
```bash
cd /Users/jleepe/repo/POAM\ Tool
python3 webapp/app.py
```

### 2. Open Browser
- URL: http://localhost:5001
- Login: `admin` / `admin`
- Open Console: Press F12

---

## ✅ Quick Tests

### Test 1: Edit Modal (2 minutes)
1. Click any POA&M in the table
2. **CHECK:** Status dropdown shows actual status (not "Ongoing / In Process")
3. **CHECK:** POC dropdown shows assigned POC (not "Select POC...")
4. **CHECK:** Due Date shows a date (not blank)
5. Change status to "Closed", save
6. Reopen same POA&M
7. **CHECK:** Status still shows "Closed"

**Expected:** ✅ All fields show saved values

---

### Test 2: Severity Mapping (3 minutes)
1. Create test file `test_severity.csv`:
```csv
Vulnerability Name,Severity,Asset Name,Operating System
Critical Test,5,server-01,Windows
High Test,4,server-02,Linux
Moderate Test,3,server-03,Windows
Low Test,2,server-04,Linux
Info Test,1,server-05,Windows
```

2. Upload the file
3. Wait for processing
4. **CHECK:** Severity column shows:
   - "Critical" (not "5")
   - "High" (not "4")
   - "Moderate" (not "3")
   - "Low" (not "2")
   - "Informational" (not "1" or "Low")

**Expected:** ✅ All severities display as words, not numbers

---

### Test 3: View All (1 minute)
1. Upload `test_simple.csv`
2. Note POA&M count
3. Upload `test_new_vulns.csv`
4. Click "View All" button
5. **CHECK:** Total count = sum of both uploads
6. Click "Latest Upload" button
7. **CHECK:** Shows only POA&Ms from second upload

**Expected:** ✅ View All shows all POA&Ms, Latest Upload shows only new ones

---

## 🐛 If Something Fails

### Edit Modal Not Working
**Check:**
1. Browser console for errors
2. Flask terminal for "✅ Applied edits" message
3. File exists: `reports/poam_edits.json`

**Fix:**
- Refresh page (F5)
- Clear browser cache
- Restart Flask server

---

### Severity Still Shows Numbers
**Check:**
1. Flask terminal for processing logs
2. CSV file has "Severity" column (case-sensitive)

**Fix:**
- Re-upload the file
- Check CSV format matches example

---

### View All Shows Wrong Count
**Check:**
1. Console logs: "✅ Loaded X total POA&Ms"
2. "Show Closed" checkbox state
3. Flask terminal: "📊 Returning X total jobs"

**Fix:**
- Uncheck then recheck "Show Closed"
- Click "View All" again
- Refresh page

---

## 📋 Console Logs to Look For

### Good Signs ✅
```
📥 Received X total jobs from backend
✅ Found X completed jobs
Loading POA&Ms from X completed jobs
✅ Loaded X total POA&Ms from X jobs
=== OPENING EDIT MODAL ===
✅ Set status to: Closed
✅ Set POC to: Network Admin
```

### Bad Signs ❌
```
Failed to load jobs
Failed to load POA&M summary
Error saving POA&M
Job not found
```

---

## 📞 Quick Reference

### Files Modified
- `webapp/templates/index.html` - POA&M mapping
- `core/original_processor.py` - Severity normalization

### Backup Location
`/Users/jleepe/repo/POAM_Tool_Backup_20251105_130946.tar.gz`

### Full Documentation
- `FIXES_APPLIED_20251105.md` - Detailed testing instructions
- `OUTSTANDING_ISSUES.md` - Updated issue tracker
- `SESSION_SUMMARY.md` - Previous session notes

---

## ✨ Expected Results

After all tests pass:
- ✅ Edit modal shows and saves all fields correctly
- ✅ Severity levels display as words (Critical, High, Moderate, Low, Informational)
- ✅ View All shows all POA&Ms from all uploads
- ✅ Latest Upload shows only POA&Ms from most recent upload
- ✅ Edits persist across page refreshes
- ✅ Dashboard metrics calculate correctly

---

**Ready to test!** 🚀

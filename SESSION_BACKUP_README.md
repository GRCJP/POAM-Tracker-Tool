# Session Backup & Recovery Guide

**Date:** November 5, 2025  
**Session ID:** POA&M Tool Development - Session 25  
**Status:** Active Development - Ready for Backup

---

## 📦 QUICK BACKUP COMMAND

Run this command to create a timestamped backup:

```bash
cd /Users/jleepe/repo
tar -czf "POAM_Tool_Backup_$(date +%Y%m%d_%H%M%S).tar.gz" "POAM Tool/"
```

**Backup will be created in:** `/Users/jleepe/repo/`

---

## 🔄 RESTORE FROM BACKUP

```bash
cd /Users/jleepe/repo
tar -xzf POAM_Tool_Backup_YYYYMMDD_HHMMSS.tar.gz
```

---

## 📂 WHAT'S INCLUDED IN BACKUP

### Application Code
- ✅ `webapp/app.py` - Flask backend with all API endpoints
- ✅ `webapp/templates/index.html` - Main dashboard (Vue.js)
- ✅ `webapp/templates/login.html` - Login page (updated with Assurit branding)
- ✅ `core/original_processor.py` - CSV processing and POA&M generation
- ✅ `core/config.py` - Configuration and constants

### Static Assets
- ✅ `webapp/static/assurit_stacked_white.png` - Stacked logo for login
- ✅ `webapp/static/assurit_logo_transparent.png` - Transparent logo
- ✅ `webapp/static/stackedlogo.png` - Dashboard logo

### Data Files
- ✅ `reports/summary_*.json` - POA&M data from scans
- ✅ `reports/poam_edits.json` - User edits (IMPORTANT!)
- ✅ `reports/POAM_*.xlsx` - Generated Excel reports

### Test Data
- ✅ `test_simple.csv` - Test scan with 149 POA&Ms
- ✅ `test_new_vulns.csv` - Test scan with 7 new POA&Ms

### Documentation
- ✅ `OUTSTANDING_ISSUES.md` - Known issues and next steps
- ✅ `SESSION_BACKUP_README.md` - This file
- ✅ `CRITICAL_ISSUE_SUMMARY.md` - Critical issue analysis
- ✅ `docs/CANONICAL_KEY_SYSTEM.md` - Data structure documentation

---

## 🚀 RESTART APPLICATION AFTER RESTORE

### On Mac/Linux:
```bash
cd "/Users/jleepe/repo/POAM Tool"
chmod +x launch_poam.sh
./launch_poam.sh
```

### On Windows:
```cmd
cd "C:\Users\jleepe\repo\POAM Tool"
"Launch POA&M Tool.bat"
```

### Manual Start:
```bash
cd "/Users/jleepe/repo/POAM Tool"
python3 webapp/app.py
```

**Access at:** http://localhost:5000

**Default Login:**
- Username: `admin`
- Password: `admin123`

---

## 🔍 VERIFY BACKUP INTEGRITY

After restoring, check these files exist:

```bash
# Check main application
ls -la webapp/app.py
ls -la webapp/templates/index.html

# Check data persistence
ls -la reports/poam_edits.json
ls -la reports/summary_*.json

# Check static assets
ls -la webapp/static/assurit_stacked_white.png

# Check test data
ls -la test_simple.csv
ls -la test_new_vulns.csv
```

---

## 📊 CURRENT STATE SUMMARY

### Working Features ✅
1. **POA&M Persistence** - POA&Ms from multiple scans are retained
2. **Consolidated Reports** - Download all POA&Ms in one Excel file
3. **Filtering** - By severity, status, system, closed status
4. **Metrics Dashboard** - Real-time counts and statistics
5. **Login Page** - Assurit branded with stacked logo
6. **File Upload** - CSV scan processing
7. **Edit Persistence** - Edits saved to `poam_edits.json`

### Known Issues ❌
1. **Edit Modal** - Status/POC/Due Date not showing current values
2. **Severity Mapping** - Raw scan severities not normalizing correctly
3. **View All Button** - May not show all POA&Ms
4. **Add New POA&M** - ID auto-generation may not work
5. **Default View** - Not all POA&Ms visible on login
6. **Duplicates** - Some POA&Ms may repeat after scan uploads

**See `OUTSTANDING_ISSUES.md` for detailed information**

---

## 🛠️ DEVELOPMENT ENVIRONMENT

### Required Dependencies
```bash
pip3 install flask flask-cors pandas openpyxl werkzeug
```

### Python Version
- Python 3.8 or higher

### Browser Requirements
- Modern browser with JavaScript enabled
- Chrome, Firefox, Safari, or Edge recommended

---

## 📝 IMPORTANT FILES TO PRESERVE

### Critical Data Files (DO NOT DELETE)
1. `reports/poam_edits.json` - Contains all user edits
2. `reports/summary_*.json` - POA&M data from scans
3. `reports/POAM_*.xlsx` - Generated reports

### Configuration Files
1. `core/config.py` - POC assignments, status options
2. `webapp/app.py` - API endpoints and business logic

### Templates (Recently Modified)
1. `webapp/templates/index.html` - Main dashboard (2623 lines)
2. `webapp/templates/login.html` - Login page (357 lines)

---

## 🔐 SECURITY NOTES

### Session Management
- Sessions stored in Flask session (server-side)
- Login required for all POA&M operations
- Default credentials should be changed in production

### File Permissions
```bash
# Ensure proper permissions after restore
chmod 755 webapp/
chmod 644 webapp/app.py
chmod 755 launch_poam.sh
chmod 600 reports/poam_edits.json  # Protect edit data
```

---

## 📈 DATA STATISTICS (Current Session)

### POA&M Counts
- **Total POA&Ms:** 156 (149 from test_simple.csv + 7 from test_new_vulns.csv)
- **Open POA&Ms:** ~150
- **Closed POA&Ms:** ~6
- **Critical Severity:** ~20
- **High Severity:** ~50

### File Sizes (Approximate)
- `webapp/templates/index.html`: ~100 KB
- `webapp/app.py`: ~40 KB
- `reports/summary_*.json`: ~50 KB each
- `reports/poam_edits.json`: ~2 KB

---

## 🎯 NEXT SESSION CHECKLIST

Before starting next session:

1. **Verify Backup Created**
   ```bash
   ls -lh /Users/jleepe/repo/POAM_Tool_Backup_*.tar.gz
   ```

2. **Review Outstanding Issues**
   ```bash
   cat "/Users/jleepe/repo/POAM Tool/OUTSTANDING_ISSUES.md"
   ```

3. **Start Application**
   ```bash
   cd "/Users/jleepe/repo/POAM Tool"
   ./launch_poam.sh
   ```

4. **Test Critical Functions**
   - [ ] Login works
   - [ ] POA&Ms load on dashboard
   - [ ] Edit modal opens
   - [ ] Can upload new scan
   - [ ] Can download reports

5. **Check Console for Errors**
   - Open browser DevTools (F12)
   - Look for JavaScript errors
   - Check Network tab for failed API calls

---

## 🐛 DEBUGGING QUICK REFERENCE

### Backend Logs
```bash
# Watch Flask logs in real-time
cd "/Users/jleepe/repo/POAM Tool"
python3 webapp/app.py
# Logs will appear in terminal
```

### Frontend Debugging
1. Open browser DevTools (F12)
2. Go to Console tab
3. Look for Vue.js logs:
   - `Loading POA&Ms from X completed jobs`
   - `✅ Loaded X total POA&Ms`
   - `=== OPENING EDIT MODAL ===`

### Check Data Files
```bash
# View edit data
cat reports/poam_edits.json | python3 -m json.tool

# List all summary files
ls -lh reports/summary_*.json

# Count POA&Ms in latest summary
cat reports/summary_*.json | grep -o '"finding_id"' | wc -l
```

---

## 📞 SUPPORT INFORMATION

### Issue Reporting
- Document issue in `OUTSTANDING_ISSUES.md`
- Include browser console logs
- Include Flask terminal output
- Note steps to reproduce

### File Locations Reference
```
/Users/jleepe/repo/POAM Tool/
├── webapp/
│   ├── app.py                          # Flask backend
│   ├── templates/
│   │   ├── index.html                  # Main dashboard
│   │   └── login.html                  # Login page
│   └── static/
│       └── assurit_stacked_white.png   # Logo
├── core/
│   ├── original_processor.py           # CSV processing
│   └── config.py                       # Configuration
├── reports/
│   ├── poam_edits.json                 # User edits
│   ├── summary_*.json                  # Scan data
│   └── POAM_*.xlsx                     # Reports
├── test_simple.csv                     # Test data
├── test_new_vulns.csv                  # Test data
├── OUTSTANDING_ISSUES.md               # Known issues
└── SESSION_BACKUP_README.md            # This file
```

---

## ✅ BACKUP VERIFICATION

After creating backup, verify with:

```bash
# List contents without extracting
tar -tzf POAM_Tool_Backup_YYYYMMDD_HHMMSS.tar.gz | head -20

# Check backup size (should be several MB)
ls -lh POAM_Tool_Backup_*.tar.gz

# Verify critical files are included
tar -tzf POAM_Tool_Backup_*.tar.gz | grep -E "(app.py|index.html|poam_edits.json)"
```

Expected output should show:
- `POAM Tool/webapp/app.py`
- `POAM Tool/webapp/templates/index.html`
- `POAM Tool/reports/poam_edits.json`

---

**Backup Ready! All changes saved and documented.**

**To resume work:** 
1. Restore from backup
2. Read `OUTSTANDING_ISSUES.md`
3. Start with Issue #1 (Edit Modal Status Field)

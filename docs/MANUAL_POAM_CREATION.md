# Manual POA&M Creation Feature

## Overview

The "Add New POA&M" feature allows users to manually create POA&Ms for security findings that are not from vulnerability scans. This is useful for tracking findings from:
- Security Assessments
- Penetration Tests
- Security Audits
- Continuous Monitoring
- Compliance Reviews
- Incident Response
- Code Reviews
- Configuration Reviews
- Manual Findings

---

## How to Use

### 1. Access the Feature
- Click the **"Add New POA&M"** button in the Quick Actions bar (green button with plus icon)
- Located next to "Upload Scan" and "Refresh" buttons

### 2. Fill in the Form

**Required Fields** (marked with *):
- **Finding Source**: Select from dropdown (Security Assessment, Pen Test, Audit, etc.)
- **Risk Level**: Critical, High, Moderate, or Low
- **Vulnerability Name**: Short descriptive name
- **Finding Description**: Detailed description of the issue
- **Point of Contact (POC)**: Assigned person/team
- **Status**: Current status (defaults to "Ongoing / In Process")
- **Scheduled Completion Date**: Target remediation date
- **Mitigation / Remediation Plan**: How to fix the issue

**Optional Fields**:
- **Control Family**: e.g., SI, AC, IA (defaults to SI)
- **Control ID**: e.g., SI-2, AC-3 (defaults to SI-2)
- **Operating System / Asset Type**: e.g., Windows Server 2019
- **Resources Required**: Teams/resources needed (defaults to "IT Security Team")
- **Notes**: Additional information

### 3. Auto-Generated Fields
- **POA&M ID**: Automatically generated as next sequential number (e.g., FECCI-150-2025)
- The system finds the highest existing POA&M number and increments it

### 4. Create the POA&M
- Click **"Create POA&M"** button (green)
- POA&M is immediately added to the dashboard
- Appears in the POA&M table with other findings

---

## Finding Source Options

The **Finding Source** dropdown includes:

1. **Vulnerability Scan** - From automated scanning tools
2. **Security Assessment** - From security reviews and assessments
3. **Penetration Test** - From pen testing activities
4. **Security Audit** - From formal security audits
5. **Continuous Monitoring** - From ongoing monitoring activities
6. **Compliance Review** - From compliance assessments
7. **Incident Response** - From security incidents
8. **Code Review** - From code security reviews
9. **Configuration Review** - From configuration assessments
10. **Manual Finding** - Manually identified issues
11. **Other** - Other sources

---

## Key Features

### Sequential ID Generation
- **Automatic**: System generates next POA&M ID
- **Format**: FECCI-XXX-YYYY (e.g., FECCI-150-2025)
- **Sequential**: Always increments from highest existing number
- **Year-based**: Includes current year

### Separate from Scan Analysis
- **Independent**: Manual POA&Ms are NOT included in scan report analysis
- **Flagged**: Marked with `isManual: true` flag
- **No Assets**: Manual POA&Ms show 0 assets (not from scan data)
- **Persistent**: Saved to summary JSON and persist across sessions

### Full Field Support
- **All Standard Fields**: Includes all fields used in scan-based POA&Ms
- **Editable**: Can be edited later using the Edit button
- **Trackable**: Appears in dashboard metrics and reports

---

## Technical Details

### Frontend (Vue.js)
**File**: `webapp/templates/index.html`

**Components**:
- Quick Actions button (line 437)
- Modal form (lines 1329-1472)
- Vue.js methods:
  - `openNewPoamModal()` - Opens form with next ID
  - `generateNextPoamId()` - Calculates next sequential ID
  - `createNewPoam()` - Validates and submits
  - `closeNewPoamModal()` - Closes form

### Backend (Flask API)
**File**: `webapp/app.py`

**Endpoint**: `POST /api/poams/create`
- Validates required fields
- Creates POA&M entry
- Adds to summary JSON
- Updates total_poams count
- Returns success/error

### Data Storage
**Location**: `reports/summary_YYYYMMDD_HHMMSS.json`

**Format**:
```json
{
  "finding_id": "FECCI-150-2025",
  "vulnerability_name": "Weak Password Policy",
  "finding_description": "Password policy does not meet NIST requirements",
  "finding_source": "Security Assessment",
  "risk_level": "Moderate",
  "status": "Ongoing / In Process",
  "poc": "Windows Desktop Administrator",
  "scheduled_completion": "2025-12-31",
  "mitigation": "Update Group Policy to enforce NIST 800-63B requirements",
  "operating_system": "Windows Server 2019",
  "control_family": "IA",
  "control_id": "IA-5",
  "resources_required": "IT Security Team, System Administrators",
  "notes": "Identified during annual security assessment",
  "affected_assets": 0,
  "assets": [],
  "is_manual": true
}
```

---

## Use Cases

### Security Assessment Findings
```
Source: Security Assessment
Vulnerability: Unencrypted Database Connections
Description: Application connects to database without TLS encryption
Risk: High
POC: Database Administrator
```

### Penetration Test Results
```
Source: Penetration Test
Vulnerability: SQL Injection in Login Form
Description: Login form vulnerable to SQL injection attacks
Risk: Critical
POC: Application Security Team
```

### Audit Findings
```
Source: Security Audit
Vulnerability: Missing Security Headers
Description: Web application missing CSP and HSTS headers
Risk: Moderate
POC: Web Development Team
```

### Continuous Monitoring
```
Source: Continuous Monitoring
Vulnerability: Unauthorized Service Running
Description: Telnet service detected running on production server
Risk: High
POC: System Administrator
```

---

## Workflow

### Creating a Manual POA&M
1. User clicks "Add New POA&M"
2. Form opens with auto-generated ID
3. User fills in required fields
4. User selects finding source from dropdown
5. User clicks "Create POA&M"
6. System validates fields
7. POA&M added to summary JSON
8. POA&M appears in dashboard immediately

### Managing Manual POA&Ms
1. **View**: Appears in POA&M table with scan-based POA&Ms
2. **Edit**: Click Edit button to modify
3. **Track**: Included in status counts and metrics
4. **Export**: Included in Excel exports
5. **Filter**: Can be filtered by status, severity, POC

### Distinguishing Manual vs Scan POA&Ms
- **Asset Count**: Manual POA&Ms show 0 assets
- **Finding Source**: Shows source type (not "Vulnerability Scan")
- **Flag**: `isManual: true` in data structure
- **Analysis**: Excluded from scan report analysis

---

## Validation Rules

### Required Fields
- Finding Source (must select from dropdown)
- Risk Level (must select: Critical/High/Moderate/Low)
- Vulnerability Name (must not be empty)
- Finding Description (must not be empty)
- POC (must select from dropdown)
- Status (must select from dropdown)
- Scheduled Completion Date (must be valid date)
- Mitigation Plan (must not be empty)

### Optional Fields
- Control Family (defaults to "SI")
- Control ID (defaults to "SI-2")
- Operating System (can be empty)
- Resources Required (defaults to "IT Security Team, System Administrators")
- Notes (can be empty)

### Validation Messages
- Missing required field: "⚠️ Please fill in all required fields (marked with *)"
- Success: "✅ POA&M created successfully!"
- Error: "❌ Failed to create POA&M: [error message]"

---

## Benefits

### Centralized Tracking
- **Single Location**: All security findings in one place
- **Consistent Format**: Same structure as scan-based POA&Ms
- **Unified Dashboard**: View all POA&Ms together

### Compliance
- **Audit Trail**: Track all security findings
- **Documentation**: Proper documentation of manual findings
- **Reporting**: Include in compliance reports

### Workflow Integration
- **Same Process**: Use same edit/update workflow
- **Status Tracking**: Track remediation progress
- **POC Assignment**: Assign responsibility

---

## Limitations

### Not Included in Scan Analysis
- Manual POA&Ms are **excluded** from scan report analysis
- They don't affect baseline comparisons
- They don't appear in scan-to-scan change logs

### No Asset Association
- Manual POA&Ms show 0 assets
- No asset detail list
- No automatic asset discovery

### Manual Entry Required
- All fields must be entered manually
- No automatic vulnerability detection
- No automatic severity calculation

---

## Future Enhancements

### Planned Features
1. **Asset Association**: Manually add affected assets
2. **Bulk Import**: Import manual POA&Ms from CSV
3. **Templates**: Pre-filled templates for common findings
4. **Attachments**: Attach evidence files
5. **Comments**: Add threaded comments
6. **History**: Track edit history

### Integration Opportunities
1. **Jira Integration**: Create Jira tickets for manual POA&Ms
2. **Email Notifications**: Notify POC when assigned
3. **Calendar Integration**: Add due dates to calendar
4. **SharePoint**: Sync to SharePoint lists

---

## Troubleshooting

### POA&M ID Not Generating
- **Cause**: No existing POA&Ms to calculate from
- **Solution**: First POA&M will be FECCI-001-2025

### Cannot Create POA&M
- **Cause**: Missing required fields
- **Solution**: Fill in all fields marked with *

### POA&M Not Appearing
- **Cause**: Browser cache
- **Solution**: Refresh page (Ctrl+R or Cmd+R)

### Duplicate POA&M IDs
- **Cause**: Multiple users creating simultaneously
- **Solution**: System prevents duplicates, refresh and try again

---

## Summary

The Manual POA&M Creation feature provides a comprehensive way to track security findings from sources other than vulnerability scans. It maintains consistency with scan-based POA&Ms while clearly identifying manual entries and excluding them from automated scan analysis.

**Key Points**:
- ✅ Easy-to-use form with all necessary fields
- ✅ Automatic sequential ID generation
- ✅ Multiple finding source options
- ✅ Integrated with existing POA&M workflow
- ✅ Separate from scan analysis
- ✅ Persistent storage in summary JSON

---

**Last Updated**: November 5, 2025  
**Status**: ✅ Implemented and Ready  
**Location**: Quick Actions Bar → "Add New POA&M"

# Overdue POA&M Review Workflow

## Status: "Overdue - Needs Review"

POA&Ms automatically transition to **"Overdue - Needs Review"** status when:
- They are **30+ days past their scheduled completion date**, OR
- The vulnerability was first detected **120+ days ago**

This status signals that manual intervention is required.

## Two-Tier Timeline System

### Timeline 1: Scan Finding → POA&M Creation
**Grace period before formal tracking begins:**
- **Critical**: 30 days
- **High**: 60 days
- **Moderate**: 90 days
- **Low**: 120 days

### Timeline 2: POA&M Remediation
**Once POA&M is created, time to remediate:**
- **Critical**: 15 days
- **High**: 30 days
- **Moderate**: 60 days
- **Low**: 180 days

## Example Flow

### Day 0: Critical Vulnerability Detected
- Status: Not yet a POA&M (in grace period)
- Action: Team has 30 days to patch before formal tracking

### Day 30: Crosses SLA Threshold
- ✅ **POA&M Created** (e.g., FECCI-001-2025)
- Status: "Ongoing / In Process"
- Due Date: Today + 15 days (Critical remediation timeline)
- Action: Team has 15 days to remediate

### Day 45: Past Due Date
- Status: "Delayed / Expired"
- Days Overdue: 0-30 days
- Action: Escalate to team, request update

### Day 75: Significantly Overdue
- Status: **"Overdue - Needs Review"**
- Days Overdue: 30+ days
- Action: **Manual review required** - see options below

## Actions for "Overdue - Needs Review" POA&Ms

When a POA&M reaches "Overdue - Needs Review" status, you must take one of these actions:

### 1. **Extend Remediation Timeline**
- **When to use**: Remediation is in progress but needs more time
- **Requirements**: 
  - Justification for delay
  - New realistic completion date
  - Management approval for Critical/High
- **Result**: 
  - Status returns to "Ongoing / In Process"
  - New due date set based on severity
  - Extension logged in change history

### 2. **Accept Risk**
- **When to use**: 
  - Remediation cost exceeds risk
  - Compensating controls in place
  - Business decision to accept the risk
- **Requirements**:
  - Risk assessment documentation
  - Management approval (required)
  - Compensating controls documented
  - Annual review required
- **Result**:
  - Status changes to "Risk Accepted"
  - POA&M remains in system for tracking
  - No longer counts toward overdue metrics

### 3. **Mark as False Positive**
- **When to use**: 
  - Vulnerability doesn't actually exist
  - Scanner misidentified the issue
  - Already patched but scanner hasn't updated
- **Requirements**:
  - Validation/evidence
  - Technical review
- **Result**:
  - Status changes to "False Positive"
  - Removed from active POA&M count
  - Logged for scanner tuning

### 4. **Update to Ongoing with New Timeline**
- **When to use**: 
  - Remediation plan is now in place
  - Resources allocated
  - Realistic timeline established
- **Requirements**:
  - Remediation plan documented
  - Resources assigned
  - New completion date
- **Result**:
  - Status returns to "Ongoing / In Process"
  - Fresh remediation timeline applied
  - Previous delays logged

## Grouping Similar Issues

### Bulk Actions for Similar POA&Ms

The system supports grouping similar vulnerabilities for bulk review:

**Group by:**
- **Canonical Key**: Same vulnerability across multiple assets
- **Product**: All vulnerabilities for same product (e.g., all Windows issues)
- **Severity**: All Critical or High vulnerabilities
- **POC**: All POA&Ms assigned to same team
- **Operating System**: All Linux, Windows, etc.

**Bulk Actions Available:**
1. **Bulk Risk Acceptance**: Accept risk for entire group (e.g., all Low severity Windows 7 issues)
2. **Bulk Extension**: Extend timeline for related issues (e.g., all issues requiring vendor patch)
3. **Bulk False Positive**: Mark entire group as false positive (e.g., scanner misconfiguration)

### Example: Bulk Risk Acceptance

**Scenario**: You have 25 "Overdue - Needs Review" POA&Ms for Windows 7 systems that are being decommissioned in 60 days.

**Action**:
1. Filter POA&Ms: Status = "Overdue - Needs Review", OS = "Windows 7"
2. Select all 25 POA&Ms
3. Choose "Bulk Risk Accept"
4. Provide justification: "Systems being decommissioned in 60 days"
5. Attach management approval
6. Submit

**Result**:
- All 25 POA&Ms change to "Risk Accepted"
- Justification logged for each
- Annual review scheduled
- Removed from overdue metrics

## Web Interface Features (Planned)

### Overdue Review Dashboard
- Filter: Show only "Overdue - Needs Review" POA&Ms
- Group by: Canonical Key, Product, Severity, POC, OS
- Bulk select: Select all in group
- Action buttons: Extend, Risk Accept, False Positive, Update
- Justification field: Required for all actions
- Approval workflow: Route to management for Critical/High

### Similar Issue Detection
- Automatically suggests grouping for:
  - Same vulnerability (canonical key)
  - Same product family
  - Same remediation approach
- Shows: "15 similar POA&Ms found - Review together?"

## Configuration

All timelines are configurable in `core/config.py`:

```python
# Timeline 1: Scan Finding → POA&M Creation
SLA_DAYS = {
    "Critical": 30,
    "High": 60,
    "Moderate": 90,
    "Low": 120
}

# Timeline 2: POA&M Remediation
POAM_REMEDIATION_DAYS = {
    "Critical": 15,
    "High": 30,
    "Moderate": 60,
    "Low": 180
}
```

## Change Tracking

All actions on "Overdue - Needs Review" POA&Ms are logged in the Change Log:

**Logged Information:**
- Timestamp
- POA&M ID
- Action taken (Extend, Risk Accept, etc.)
- Previous status → New status
- Previous due date → New due date
- Justification
- User who performed action
- Management approval (if applicable)

## Reports

### Overdue Review Report
Shows all POA&Ms requiring review with:
- Days overdue
- Severity
- Affected assets
- POC assigned
- Suggested action
- Similar POA&Ms count

### Risk Acceptance Report
Shows all "Risk Accepted" POA&Ms with:
- Acceptance date
- Justification
- Approver
- Next review date
- Compensating controls

## Best Practices

1. **Review Weekly**: Check "Overdue - Needs Review" POA&Ms weekly
2. **Group Similar**: Always look for similar issues to handle in bulk
3. **Document Decisions**: Provide clear justification for all actions
4. **Set Realistic Timelines**: When extending, be realistic about completion dates
5. **Track Trends**: Monitor which vulnerabilities frequently become overdue
6. **Tune Scanners**: Use false positive data to improve scanner accuracy
7. **Annual Review**: Review all "Risk Accepted" POA&Ms annually

## Next Steps

To implement the web interface for this workflow:
1. Add "Overdue Review" tab to dashboard
2. Add grouping/filtering controls
3. Add bulk action buttons
4. Add justification/approval forms
5. Add similar issue detection
6. Add change log viewer

---

**Status**: Configuration complete, web interface features pending
**Last Updated**: 2024-11-05

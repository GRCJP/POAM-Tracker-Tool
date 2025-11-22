# Risk Acceptance Implementation

## 🎯 Overview

The POAM tool now properly handles **Risk Accepted** findings by splitting them into separate POAMs for tracking and compliance purposes.

---

## 📋 Business Requirements

### **Requirement 1: Track Risk Accepted Findings**
- ✅ Show ignored findings in POAMs (for tracking/justification)
- ✅ Maintain audit trail of what was risk accepted and why

### **Requirement 2: Split Partially-Ignored Groups**
- ✅ If a group has BOTH active and ignored findings → Create 2 POAMs
- ✅ One POAM for active remediation
- ✅ One POAM for risk accepted tracking

### **Requirement 3: Asset Detail = Raw Results**
- ✅ Asset Detail sheet shows all findings for that POAM
- ✅ Allows analyst to understand the finding details

### **Requirement 4: POAM Closure Logic**
- ✅ POAM closes when all **active** findings are remediated
- ✅ Risk Accepted POAMs remain as permanent record

### **Requirement 5: Descriptive Titles**
- ✅ Active: "Apache Tomcat"
- ✅ Risk Accepted: "Apache Tomcat (Risk Accepted)"

---

## 🔧 Implementation Details

### **1. Grouping Logic Enhancement**

**File**: `core/original_processor.py` - Lines 492-498

```python
# Add risk acceptance dimension to group key
is_ignored = row.get("Ignored", False)
if is_ignored:
    group_key = f"{base_group_key}_RISK_ACCEPTED"
else:
    group_key = base_group_key
```

**How it works:**
- During grouping, check if vulnerability is marked as "Ignored" in Qualys
- If ignored → Add `_RISK_ACCEPTED` suffix to group key
- This creates separate groups for active vs risk accepted findings

### **2. Vulnerability Name Formatting**

**File**: `core/poam_builder.py` - Lines 317-326

```python
# Handle risk accepted suffix
is_risk_accepted = group_key.endswith("_RISK_ACCEPTED")
clean_group_key = group_key.replace("_RISK_ACCEPTED", "") if is_risk_accepted else group_key

# Format vulnerability name with proper spacing and risk accepted label
vulnerability_name = clean_group_key.replace("_", " ")

if is_risk_accepted:
    vulnerability_name = f"{vulnerability_name} (Risk Accepted)"
```

**Result:**
- Group key: `Apache_Tomcat_RISK_ACCEPTED`
- Vulnerability Name: `Apache Tomcat (Risk Accepted)`

### **3. Status Enforcement**

**File**: `core/poam_builder.py` - Lines 344-346

```python
# Force Risk Accepted status for risk accepted POAMs
if is_risk_accepted:
    status_scan = "Risk Accepted"
```

**Ensures:**
- All POAMs with `_RISK_ACCEPTED` suffix get "Risk Accepted" status
- No confusion with other statuses

---

## 📊 Example Scenarios

### **Scenario 1: All Findings Active**

**Input:**
- 12 Apache Tomcat findings
- 0 ignored

**Output:**
- **1 POAM**: "Apache Tomcat"
- Status: Open
- Findings: 12

---

### **Scenario 2: All Findings Ignored**

**Input:**
- 12 Apache Tomcat findings
- 12 ignored

**Output:**
- **1 POAM**: "Apache Tomcat (Risk Accepted)"
- Status: Risk Accepted
- Findings: 12

---

### **Scenario 3: Partially Ignored** ⭐ **KEY SCENARIO**

**Input:**
- 12 Apache Tomcat findings
- 8 ignored (legacy servers, can't patch)
- 4 active (production servers, need patching)

**Output:**
- **POAM 1**: "Apache Tomcat"
  - Status: Open
  - Findings: 4 active
  - Asset Detail: Shows 4 production servers
  - Closes when these 4 are remediated
  
- **POAM 2**: "Apache Tomcat (Risk Accepted)"
  - Status: Risk Accepted
  - Findings: 8 ignored
  - Asset Detail: Shows 8 legacy servers
  - Permanent record of risk acceptance

---

## 📈 POAM Lifecycle

### **Timeline Example:**

**Day 1: Initial Scan**
- 12 Apache Tomcat findings detected
- All active
- **1 POAM created**: "Apache Tomcat" (Open)

**Day 30: Risk Acceptance Decision**
- Business decides 8 findings can't be remediated (legacy systems)
- Mark 8 as "Ignored" in Qualys
- Re-run POAM tool

**Result:**
- **POAM 1**: "Apache Tomcat" (Open) - 4 findings
- **POAM 2**: "Apache Tomcat (Risk Accepted)" - 8 findings

**Day 60: Remediation Complete**
- Patch 4 production servers
- Re-run POAM tool

**Result:**
- **POAM 1**: "Apache Tomcat" (Completed) ✅
- **POAM 2**: "Apache Tomcat (Risk Accepted)" (Risk Accepted) - unchanged

---

## 🎯 Status Logic

### **3 Clear Statuses:**

| Status | Meaning | When Applied |
|--------|---------|--------------|
| **Open** | Has active findings to remediate | Group has non-ignored findings |
| **Completed** | All active findings remediated | All findings in group are resolved |
| **Risk Accepted** | All findings are ignored | All findings in group are marked as ignored |

### **No Partial States:**
- ❌ No "Partially Risk Accepted"
- ✅ Clean separation via 2 POAMs
- ✅ Clear metrics and reporting

---

## 📊 Metrics & Reporting

### **Clean Calculations:**

```
Total POAMs: 2
├── Open: 0
├── Completed: 1  (Active POAM after remediation)
└── Risk Accepted: 1  (Risk Accepted POAM)
```

### **No Ambiguity:**
- Count of "Open" POAMs = work remaining
- Count of "Risk Accepted" POAMs = accepted risk
- Count of "Completed" POAMs = work done

---

## 🔍 Asset Detail Sheet

### **Purpose:**
Shows raw scan data for each POAM

### **For Active POAM:**
```
POA&M ID: FECCI-001-2024
Asset Name: PROD-SERVER-01
Vulnerability: Apache Tomcat 9.0.50 RCE
Status: Active
```

### **For Risk Accepted POAM:**
```
POA&M ID: FECCI-002-2024
Asset Name: LEGACY-SERVER-01
Vulnerability: Apache Tomcat 9.0.50 RCE
Status: Risk Accepted
```

**Benefits:**
- Full audit trail
- Understand which specific assets/CVEs are risk accepted
- Justification documentation

---

## 🚀 Usage Workflow

### **Step 1: Initial Scan**
1. Export Qualys CSV
2. Run POAM tool
3. Review POAMs

### **Step 2: Risk Acceptance Decision**
1. Identify findings that can't be remediated
2. Mark as "Ignored" in Qualys
3. Document justification in Qualys

### **Step 3: Re-Process**
1. Export updated Qualys CSV
2. Run POAM tool again
3. **Result**: Separate POAMs for active vs risk accepted

### **Step 4: Remediation**
1. Patch active findings
2. Re-scan with Qualys
3. Run POAM tool
4. **Result**: Active POAM closes, Risk Accepted POAM remains

---

## ⚙️ Configuration

### **Qualys Field Mapping:**
- **Ignored** column in Qualys CSV = Risk Accepted
- Boolean field: True/False
- Parsed automatically by tool

### **No Additional Configuration Needed:**
- Works automatically based on Qualys data
- No manual POAM splitting required
- Clean separation handled by code

---

## 🧪 Testing

### **Test Case 1: All Active**
```python
# Input: 10 findings, 0 ignored
# Expected: 1 POAM (Active)
```

### **Test Case 2: All Ignored**
```python
# Input: 10 findings, 10 ignored
# Expected: 1 POAM (Risk Accepted)
```

### **Test Case 3: Mixed**
```python
# Input: 10 findings, 6 ignored, 4 active
# Expected: 2 POAMs (1 Active, 1 Risk Accepted)
```

### **Test Case 4: Remediation**
```python
# Input: Previously had 2 POAMs, now 4 active findings remediated
# Expected: Active POAM → Completed, Risk Accepted POAM → unchanged
```

---

## 📝 Benefits

### **For Security Teams:**
- ✅ Clear tracking of what's being remediated vs accepted
- ✅ No confusion about POAM status
- ✅ Clean metrics for reporting

### **For Compliance:**
- ✅ Full audit trail of risk acceptance
- ✅ Documentation of which assets are risk accepted
- ✅ Justification tracking via Qualys

### **For Management:**
- ✅ Clear view of active work vs accepted risk
- ✅ Simple status: Open, Completed, Risk Accepted
- ✅ No ambiguous "partially" states

---

## 🔄 Migration from Old Reports

### **Old Behavior:**
- Mixed active and ignored findings in same POAM
- Unclear status
- Difficult to track what's actually being worked

### **New Behavior:**
- Clean separation
- Clear status per POAM
- Easy to track remediation progress

### **Migration Steps:**
1. Re-export Qualys CSV
2. Run updated POAM tool
3. Review new POAMs
4. Validate separation is correct

---

## 📞 Support

### **Common Questions:**

**Q: What if I change my mind and want to remediate a risk accepted finding?**
A: Unmark it as "Ignored" in Qualys, re-export, re-run tool. It will move to active POAM.

**Q: Can I have multiple risk accepted POAMs for same application?**
A: Yes, if you have different product lines (e.g., "Apache Tomcat (Risk Accepted)" and "Apache HTTP Server (Risk Accepted)")

**Q: Does this affect baseline comparison?**
A: Yes, baseline tracks both active and risk accepted POAMs separately.

**Q: What if all findings are remediated except risk accepted ones?**
A: Active POAM closes as "Completed", Risk Accepted POAM remains as permanent record.

---

**Version**: 2.0  
**Date**: November 4, 2025  
**Status**: ✅ Implemented and Ready for Testing

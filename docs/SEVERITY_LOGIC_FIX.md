# Severity Logic Fix - Nov 5, 2025

## Issue Identified
POA&M groups were not correctly determining severity based on the vulnerabilities they contained. The severity counting was only happening for unique assets, not for all vulnerability instances.

## Root Cause
In `core/original_processor.py`, the severity count was only incremented when adding a **new unique asset** to a group:

```python
# OLD CODE (INCORRECT)
if asset_id not in groups[canonical_key]["asset_set"]:
    groups[canonical_key]["assets"].append(vuln_detail)
    groups[canonical_key]["asset_set"].add(asset_id)
    groups[canonical_key]["severity_counts"][severity] += 1  # ❌ Only counted once per asset
```

This meant:
- 10 Critical vulnerabilities on 5 assets = only 5 Critical counted
- Severity determination was based on unique assets, not total vulnerability instances

## Fix Applied

### 1. Count All Vulnerability Instances
**File**: `core/original_processor.py` (line 735-741)

```python
# NEW CODE (CORRECT)
groups[canonical_key]["vulnerabilities"].append(vuln_detail)

# Count severity for every vulnerability instance (for proper severity determination)
groups[canonical_key]["severity_counts"][severity] += 1  # ✅ Counts every vuln

# Update group metadata (only if asset not already counted)
if asset_id not in groups[canonical_key]["asset_set"]:
    groups[canonical_key]["assets"].append(vuln_detail)
    groups[canonical_key]["asset_set"].add(asset_id)
```

### 2. Enhanced Severity Determination Logic
**File**: `core/poam_builder.py` (line 158-201)

```python
def determine_group_severity(group_data: Dict) -> str:
    """
    Determine the overall severity for a group.
    
    Logic:
    - If ANY Critical findings exist -> Critical
    - If ANY High findings exist (and no Critical) -> High
    - Otherwise use majority rule between Moderate/Low
    
    This ensures critical/high findings are never downgraded, while
    moderate/low findings use majority voting.
    """
    severity_counts = group_data.get("severity_counts", {})
    
    critical = severity_counts.get("Critical", 0)
    high = severity_counts.get("High", 0)
    moderate = severity_counts.get("Moderate", 0)
    low = severity_counts.get("Low", 0)
    
    # If any Critical findings, group is Critical
    if critical > 0:
        return "Critical"
    
    # If any High findings, group is High
    if high > 0:
        return "High"
    
    # For Moderate/Low, use majority
    if moderate >= low:
        return "Moderate"
    else:
        return "Low"
```

## Severity Logic Rules

### Priority-Based (Critical/High)
- **ANY Critical vulnerability** → POA&M is Critical
- **ANY High vulnerability** (no Critical) → POA&M is High

### Majority-Based (Moderate/Low)
- **More Moderate than Low** → POA&M is Moderate
- **More Low than Moderate** → POA&M is Low

## Examples

| Vulnerability Counts | Result | Reason |
|---------------------|--------|--------|
| C:1, H:0, M:0, L:0 | Critical | Any Critical present |
| C:1, H:10, M:20, L:5 | Critical | Any Critical present |
| C:0, H:5, M:20, L:0 | High | Any High present (no Critical) |
| C:0, H:0, M:10, L:2 | Moderate | Majority Moderate |
| C:0, H:0, M:2, L:10 | Low | Majority Low |

## Testing Results

```
Testing Severity Logic:
============================================================
✅ All Critical: Critical (expected Critical)
   Counts: C=5, H=0, M=0, L=0

✅ Mix with Critical: Critical (expected Critical)
   Counts: C=1, H=10, M=20, L=5

✅ High and Moderate: High (expected High)
   Counts: C=0, H=5, M=20, L=0

✅ Only Moderate: Moderate (expected Moderate)
   Counts: C=0, H=0, M=10, L=2

✅ Majority Low: Low (expected Low)
   Counts: C=0, H=0, M=2, L=10
```

## Current Scan Results
The current scan file has **all Moderate** vulnerabilities, which is why all POA&Ms show as Moderate. This is correct behavior - the logic is now ready for future scans with Critical/High findings.

## Impact
- ✅ Severity counts now reflect **all vulnerability instances**
- ✅ Critical/High findings are **never downgraded**
- ✅ Moderate/Low use **majority voting**
- ✅ Logic tested and verified with multiple scenarios
- ✅ Ready for scans with mixed severity levels

## Files Modified
1. `core/original_processor.py` - Fixed severity counting
2. `core/poam_builder.py` - Enhanced severity determination logic

---

**Status**: ✅ FIXED AND TESTED
**Date**: 2025-11-05
**Impact**: Critical - ensures POA&M severity accurately reflects vulnerability risk

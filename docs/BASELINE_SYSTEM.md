# Baseline System - Tracking POA&M Changes Over Time

## What Are Baselines?

**Baselines** are snapshots of your vulnerability data that allow the system to track changes between scans.

### Location
```
reports/baselines/
└── snapshot_YYYYMMDD_HHMMSS.json
```

### Current Status
- **1 baseline file** (38 KB)
- Created: November 5, 2025, 10:43 AM

---

## Why Baselines Are Needed ✅

### 1. Track POA&M Changes
Baselines let you see what changed between scans:
- **New vulnerabilities** → Create new POA&Ms
- **Fixed vulnerabilities** → Close POA&Ms
- **Reopened vulnerabilities** → Reopen POA&Ms
- **Asset changes** → Update affected systems

### 2. Generate Change Logs
The Excel report includes a **Change Log** sheet showing:
- New POA&Ms since last scan
- Closed POA&Ms
- Modified POA&Ms
- Asset count changes

### 3. Prevent Duplicate POA&Ms
Without baselines:
```
Scan 1: Find vulnerability → Create FECCI-001
Scan 2: Same vulnerability → Create FECCI-002 (DUPLICATE!)
```

With baselines:
```
Scan 1: Find vulnerability → Create FECCI-001
Scan 2: Same vulnerability → Match to FECCI-001 (no duplicate)
```

### 4. Maintain POA&M History
- Sequential POA&M IDs (FECCI-001, 002, 003...)
- Track when vulnerabilities first appeared
- Track when they were remediated
- Detect regressions (vulnerability comes back)

---

## How Baselines Work

### Process Flow
```
1. Upload new scan
   ↓
2. Load latest baseline (if exists)
   ↓
3. Compare current scan to baseline
   ↓
4. Identify changes:
   - New vulnerabilities
   - Closed vulnerabilities
   - Modified vulnerabilities
   ↓
5. Generate POA&Ms and Change Log
   ↓
6. Save new baseline snapshot
```

### Baseline Contents
```json
{
  "canonical_key": {
    "vulnerabilities": [
      {
        "asset_name": "HOST-ABC123",
        "asset_ip": "10.0.1.5",
        "severity": "Moderate",
        "first_detected": "2025-10-01",
        "last_detected": "2025-11-05"
      }
    ],
    "assets": [...],
    "severity_counts": {
      "Critical": 0,
      "High": 0,
      "Moderate": 5,
      "Low": 0
    },
    "first_detected": "2025-10-01",
    "last_detected": "2025-11-05"
  }
}
```

---

## Baseline Management

### Automatic Management ✅
The system automatically:
- Creates baseline after each scan
- Uses latest baseline for comparison
- Keeps only recent baselines (configurable)

### Manual Management

**View baselines**:
```bash
ls -lh reports/baselines/
```

**Check baseline age**:
```bash
ls -lt reports/baselines/ | head -5
```

**Remove old baselines** (if needed):
```bash
# Keep only last 5 baselines
cd reports/baselines
ls -t snapshot_*.json | tail -n +6 | xargs rm
```

---

## Baseline Options

### When Processing Scans

**Option 1: Use Latest Baseline** (default)
```python
process_csv_to_poam_canonical(
    csv_path="scan.csv",
    baseline_mode="latest"  # Uses most recent baseline
)
```

**Option 2: Use Specific Baseline**
```python
process_csv_to_poam_canonical(
    csv_path="scan.csv",
    baseline_mode="specific",
    baseline_file="reports/baselines/snapshot_20251105_104314.json"
)
```

**Option 3: No Baseline** (fresh start)
```python
process_csv_to_poam_canonical(
    csv_path="scan.csv",
    baseline_mode="none"  # Start fresh, no comparison
)
```

### In Web Application

The web app automatically uses the latest baseline when processing uploads.

---

## Storage & Performance

### File Size
- **Typical baseline**: 30-50 KB
- **Large environment**: 100-200 KB
- **Very large**: 500 KB - 1 MB

### Storage Impact
```
1 baseline per scan
Weekly scans = 52 baselines/year
Average 50 KB each = 2.6 MB/year

Monthly cleanup recommended
```

### Performance
- **Load time**: < 100ms for typical baseline
- **Compare time**: < 500ms for typical scan
- **Minimal impact** on processing

---

## Cleanup Recommendations

### Keep Recent Baselines
**Recommended**: Keep last 10-20 baselines
- Allows comparison across multiple scans
- Tracks trends over time
- Minimal storage impact

### Cleanup Schedule
**Monthly**: Remove baselines older than 3 months
**Quarterly**: Archive baselines older than 6 months

### Cleanup Script
```bash
#!/bin/bash
# Keep only last 20 baselines

cd reports/baselines
KEEP=20

# Count current baselines
CURRENT=$(ls -1 snapshot_*.json 2>/dev/null | wc -l)

if [ $CURRENT -gt $KEEP ]; then
    echo "Found $CURRENT baselines, keeping $KEEP most recent"
    ls -t snapshot_*.json | tail -n +$((KEEP + 1)) | xargs rm
    echo "✅ Cleanup complete"
else
    echo "Only $CURRENT baselines, no cleanup needed"
fi
```

---

## When to Reset Baselines

### Scenarios for Fresh Start

**1. Major Environment Change**
- Infrastructure migration
- Mass system updates
- Asset inventory changes

**2. Testing/Development**
- Testing new scan formats
- Validating processing logic
- Development work

**3. Data Quality Issues**
- Corrupted baseline
- Incorrect grouping
- Need to reprocess from scratch

### How to Reset

**Option A: Delete All Baselines**
```bash
rm reports/baselines/snapshot_*.json
```
Next scan will create fresh baseline.

**Option B: Use Web App Reset**
1. Go to Settings tab
2. Click "Reset Application"
3. Choose "Keep latest baseline" or "Full reset"

---

## Troubleshooting

### Issue: Too Many Baselines
**Symptom**: Hundreds of baseline files
**Solution**: Run cleanup script (keep last 20)

### Issue: No Baseline Found
**Symptom**: "No baseline found" warning
**Solution**: Normal for first scan, baseline will be created

### Issue: Baseline Too Old
**Symptom**: Large change log, many "new" POA&Ms
**Solution**: Expected if baseline is weeks/months old

### Issue: Corrupted Baseline
**Symptom**: Processing errors, JSON parse errors
**Solution**: Delete corrupted baseline, use previous one

---

## Best Practices

### ✅ DO
- Keep last 10-20 baselines
- Run monthly cleanup
- Use latest baseline for normal scans
- Archive old baselines if needed

### ❌ DON'T
- Delete all baselines (loses history)
- Keep hundreds of baselines (wastes space)
- Manually edit baseline files
- Use very old baselines for comparison

---

## Summary

### Are Baselines Needed? ✅ YES

**Critical Functions**:
1. ✅ Track changes between scans
2. ✅ Prevent duplicate POA&Ms
3. ✅ Generate change logs
4. ✅ Maintain POA&M history
5. ✅ Detect regressions

**Storage Impact**: Minimal (2-3 MB/year)

**Performance Impact**: Negligible (< 1 second)

**Recommendation**: 
- **Keep baselines** - they're essential
- **Clean up monthly** - keep last 20
- **Don't delete all** - you'll lose history

### Current Status
```
Location: reports/baselines/
Files: 1 baseline (38 KB)
Status: ✅ Healthy
Action: None needed
```

---

**Last Updated**: November 5, 2025
**Status**: ✅ Working correctly
**Recommendation**: Keep baselines, clean up monthly if > 20 files

# POA&M Tool - Data Reset Guide

## Overview
The reset utility allows you to clear old data and start fresh while optionally keeping specific baselines for reprocessing.

## Quick Start

### Mac/Linux:
```bash
./reset.sh
```

### Windows:
Double-click: `Reset Data.bat`

### Command Line:
```bash
python3 reset_data.py
```

## Reset Options

### 1. Complete Reset
- **Deletes**: All reports, summaries, baselines, job history, uploads
- **Use when**: Starting completely fresh
- **Result**: Next scan creates new baseline

### 2. Keep Latest Baseline
- **Deletes**: All reports and summaries
- **Keeps**: Most recent baseline snapshot
- **Use when**: Want to reprocess with same baseline
- **Result**: Next scan compares against kept baseline

### 3. Keep Specific Baseline
- **Deletes**: All reports and summaries
- **Keeps**: Baseline you select from list
- **Use when**: Want to use older baseline for comparison
- **Result**: Next scan compares against selected baseline

### 4. Keep Latest Reports
- **Deletes**: Older reports and summaries
- **Keeps**: Last N reports and their baseline
- **Use when**: Just cleaning up old data
- **Result**: Recent history preserved

## Typical Workflow

### Scenario: Bad Data, Need to Reprocess

1. **Run reset utility**:
   ```bash
   ./reset.sh
   ```

2. **Choose option 2 or 3** to keep a baseline

3. **Upload your 2 CSV files in order**:
   - First CSV: Establishes or uses kept baseline
   - Second CSV: Compares against baseline

4. **Review results** with proper comparison

## Safety Features

✅ **Automatic Backup**: All data backed up to `backups/` before deletion  
✅ **Confirmation Required**: Must type "yes" to proceed  
✅ **Detailed Summary**: Shows what will be deleted  
✅ **Selective Keep**: Choose what to preserve  

## Backup Location

Backups are saved to:
```
backups/backup_YYYYMMDD_HHMMSS/
├── reports/
│   ├── POAM_*.xlsx
│   ├── summary_*.json
│   └── baselines/
│       └── snapshot_*.json
├── jobs.json
└── uploads/
```

## Command Line Options

### Interactive Mode (default):
```bash
python3 reset_data.py
```

### Quick Full Reset (no prompts):
```bash
python3 reset_data.py --full
```

## Examples

### Example 1: Start Fresh
```bash
./reset.sh
# Choose: 1 (Complete reset)
# Type: yes
# Upload new CSV files
```

### Example 2: Reprocess with Same Baseline
```bash
./reset.sh
# Choose: 2 (Keep latest baseline)
# Type: yes
# Upload CSV files - will use kept baseline
```

### Example 3: Compare Two Specific Scans
```bash
./reset.sh
# Choose: 3 (Keep specific baseline)
# Select baseline from list
# Type: yes
# Upload second CSV - will compare against selected baseline
```

## Troubleshooting

### "No baselines found"
- You have no existing baselines
- Use option 1 (Complete reset) instead
- First upload will create new baseline

### "Only X reports available"
- Trying to keep more reports than exist
- Choose smaller number or different option

### Reset doesn't appear in web interface
- Refresh browser after reset
- Restart web server if needed

## Best Practices

1. **Always review backup location** after reset
2. **Keep at least one baseline** for comparison tracking
3. **Upload scans in chronological order** for proper trending
4. **Use descriptive CSV filenames** to track scan dates
5. **Document your baseline choice** for audit trail

## Integration with Web Interface

After reset:
1. Web interface automatically detects clean state
2. Upload tab ready for new files
3. Dashboard shows empty state
4. First upload establishes baseline
5. Second upload shows comparison

## Recovery

If you need to restore from backup:
```bash
# Copy backup back to main directories
cp -r backups/backup_YYYYMMDD_HHMMSS/reports/* reports/
cp backups/backup_YYYYMMDD_HHMMSS/jobs.json webapp/
cp -r backups/backup_YYYYMMDD_HHMMSS/uploads/* webapp/uploads/
```

## Support

For issues or questions:
- Check backup directory first
- Review console output for errors
- Ensure Python 3.10+ is installed
- Verify file permissions

---

**Remember**: All resets create automatic backups. Your data is safe!

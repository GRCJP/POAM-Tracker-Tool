# FEC POA&M Management System - Data Storage

## 📁 Where Does Data Go?

### File System Storage Locations

```
POAM Tool/
├── webapp/
│   └── uploads/              ← Uploaded CSV files stored here
│       └── 20251104_143052_VM_vulns.csv
│
├── reports/                  ← Generated POA&M Excel files
│   ├── POAM_20251104_094105.xlsx
│   ├── POAM_20251104_143210.xlsx
│   └── baselines/            ← Baseline snapshots (JSON)
│       ├── snapshot_20251104_094105.json
│       └── snapshot_20251104_143210.json
│
└── (No database - all file-based)
```

---

## 🔄 Data Flow

### 1. Upload Phase
```
User uploads CSV
    ↓
Saved to: webapp/uploads/TIMESTAMP_filename.csv
    ↓
Job created in memory (processing_jobs dictionary)
```

**Location**: `/Users/jleepe/repo/POAM Tool/webapp/uploads/`

**Example**:
```
webapp/uploads/20251104_143052_VM_vulns_fecfe3hp_20250926_SCRUBBED.csv
```

### 2. Processing Phase
```
CSV file read from uploads/
    ↓
Processed by core/original_processor.py
    ↓
Excel report generated
    ↓
Saved to: reports/POAM_TIMESTAMP.xlsx
```

**Location**: `/Users/jleepe/repo/POAM Tool/reports/`

**Example**:
```
reports/POAM_20251104_094105.xlsx
```

### 3. Baseline Phase (Optional)
```
If baseline enabled:
    ↓
Snapshot saved to: reports/baselines/snapshot_TIMESTAMP.json
```

**Location**: `/Users/jleepe/repo/POAM Tool/reports/baselines/`

**Example**:
```json
{
  "timestamp": "2025-11-04T09:41:05",
  "vulnerabilities": {
    "QID_12345": {
      "title": "Chrome Vulnerability",
      "severity": "Critical",
      "assets": ["host1", "host2"]
    }
  }
}
```

---

## 💾 Storage Details

### Uploaded CSV Files

**Directory**: `webapp/uploads/`

**Naming**: `YYYYMMDD_HHMMSS_original_filename.csv`

**Size**: Up to 500MB per file

**Retention**: 
- Currently: Kept indefinitely
- Recommended: Delete after 30 days (manual cleanup)

**Example Files**:
```bash
webapp/uploads/
├── 20251104_093045_VM_vulns_scan1.csv    (83 MB)
├── 20251104_143052_VM_vulns_scan2.csv    (75 MB)
└── 20251104_150230_VM_vulns_scan3.csv    (92 MB)
```

### Generated Reports

**Directory**: `reports/`

**Naming**: `POAM_YYYYMMDD_HHMMSS.xlsx`

**Size**: Typically 500KB - 2MB per report

**Retention**:
- Currently: Kept indefinitely
- Recommended: Archive after 90 days

**Contents**:
- POA&M Summary sheet
- Asset Detail sheet
- Summary Statistics sheet
- Change Log sheet (if baseline used)

**Example Files**:
```bash
reports/
├── POAM_20251104_094105.xlsx    (823 KB)
├── POAM_20251104_143210.xlsx    (756 KB)
└── POAM_20251104_150345.xlsx    (891 KB)
```

### Baseline Snapshots

**Directory**: `reports/baselines/`

**Naming**: `snapshot_YYYYMMDD_HHMMSS.json`

**Size**: Typically 100KB - 5MB per snapshot

**Format**: JSON

**Purpose**: Track vulnerability changes between scans

**Example Files**:
```bash
reports/baselines/
├── snapshot_20251104_094105.json    (1.2 MB)
├── snapshot_20251104_143210.json    (1.1 MB)
└── snapshot_20251104_150345.json    (1.3 MB)
```

---

## 🗄️ In-Memory Storage

### Processing Jobs Dictionary

**Location**: RAM (Python dictionary in `webapp/app.py`)

**Lifetime**: Lost when server restarts

**Structure**:
```python
processing_jobs = {
    'uuid-1234-5678': {
        'id': 'uuid-1234-5678',
        'filename': 'VM_vulns.csv',
        'filepath': 'webapp/uploads/20251104_143052_VM_vulns.csv',
        'status': 'completed',
        'progress': 100,
        'created_at': '2025-11-04T14:30:52',
        'completed_at': '2025-11-04T14:31:23',
        'result': {
            'report_path': 'reports/POAM_20251104_143123.xlsx',
            'report_filename': 'POAM_20251104_143123.xlsx'
        }
    }
}
```

**Note**: This is why job history disappears when you restart the server!

---

## 📊 Storage Requirements

### Current Setup (Local Development)

**Typical Usage**:
- 10 scans/month
- 80MB average CSV size
- 800KB average report size

**Monthly Storage**:
```
Uploads:  10 × 80MB  = 800 MB
Reports:  10 × 800KB = 8 MB
Baselines: 10 × 1MB  = 10 MB
Total:                 818 MB/month
```

**Annual Storage**: ~10 GB/year

### Production Recommendations

**For AWS Deployment**:
- **EBS Volume**: 50GB (current setup)
- **S3 Backup**: Sync to S3 hourly
- **Lifecycle**: Delete uploads after 30 days, archive reports after 90 days

**Storage Costs** (AWS):
```
EBS 50GB:     $5/month
S3 Storage:   $1-3/month (with lifecycle)
Total:        ~$6-8/month
```

---

## 🧹 Cleanup & Maintenance

### Manual Cleanup (Current)

```bash
# Delete old uploads (older than 30 days)
find webapp/uploads -name "*.csv" -mtime +30 -delete

# Delete old baselines (older than 90 days)
find reports/baselines -name "*.json" -mtime +90 -delete

# Archive old reports (move to archive folder)
mkdir -p reports/archive
find reports -name "POAM_*.xlsx" -mtime +90 -exec mv {} reports/archive/ \;
```

### Automated Cleanup (Recommended)

Add to `webapp/app.py`:
```python
import schedule
import time

def cleanup_old_files():
    # Delete uploads older than 30 days
    cutoff = datetime.now() - timedelta(days=30)
    for file in UPLOAD_FOLDER.glob('*.csv'):
        if datetime.fromtimestamp(file.stat().st_mtime) < cutoff:
            file.unlink()
    
    # Delete baselines older than 90 days
    cutoff = datetime.now() - timedelta(days=90)
    for file in BASELINES_FOLDER.glob('*.json'):
        if datetime.fromtimestamp(file.stat().st_mtime) < cutoff:
            file.unlink()

# Run daily at 2 AM
schedule.every().day.at("02:00").do(cleanup_old_files)
```

---

## 🔄 AWS S3 Integration (Current Setup)

### Automatic Backup to S3

**Configured in**: `aws-deploy/cloudformation-internal-team.yaml`

**Cron Job** (runs hourly):
```bash
/usr/local/bin/sync-reports-to-s3.sh
```

**Script**:
```bash
#!/bin/bash
aws s3 sync /opt/poam-tool/reports s3://BUCKET-NAME/reports/ --delete
aws s3 sync /opt/poam-tool/uploads s3://BUCKET-NAME/uploads/ --delete
```

**S3 Lifecycle** (configured):
- Transition to Infrequent Access after 30 days
- Delete after 90 days

---

## 📈 Monitoring Storage

### Check Disk Usage

```bash
# Total size of uploads
du -sh webapp/uploads/

# Total size of reports
du -sh reports/

# Total size of baselines
du -sh reports/baselines/

# List largest files
find . -type f -size +10M -exec ls -lh {} \; | sort -k5 -hr
```

### Expected Output:
```
webapp/uploads/     2.4G
reports/            156M
reports/baselines/  45M
```

---

## 🔐 Data Security

### Local Development:
- Files stored in project directory
- No encryption at rest
- Protected by OS file permissions
- Login required to access via web

### AWS Production:
- **EFS**: Encrypted at rest
- **S3**: Encrypted at rest
- **In-transit**: HTTPS only
- **Access**: IAM roles, no public access

---

## 🎯 Summary

### Where Data Goes:

| Data Type | Location | Size | Retention |
|-----------|----------|------|-----------|
| **Uploaded CSVs** | `webapp/uploads/` | 50-100MB each | 30 days |
| **POA&M Reports** | `reports/` | 500KB-2MB each | 90 days |
| **Baselines** | `reports/baselines/` | 1-5MB each | 90 days |
| **Job Metadata** | RAM (in-memory) | Minimal | Until restart |

### Storage Growth:
- **10 scans/month**: ~800 MB/month
- **Annual**: ~10 GB/year
- **AWS**: Auto-synced to S3 with lifecycle policies

### Cleanup:
- **Manual**: Run cleanup commands monthly
- **Automated**: Configure cron jobs
- **AWS**: S3 lifecycle policies handle it

**All data is file-based - no database required!** 📁

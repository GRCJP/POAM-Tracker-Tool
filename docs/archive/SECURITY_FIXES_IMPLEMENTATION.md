# 🔒 Security Fixes Implementation Guide

This document provides step-by-step instructions for implementing the HIGH priority security fixes identified in the OWASP analysis.

---

## Overview

**Status**: Security utilities module created ✅  
**Location**: `core/security_utils.py`  
**Next Steps**: Integrate security functions into existing code

---

## Implementation Checklist

### ✅ Completed
- [x] Created `core/security_utils.py` with security functions
- [x] Implemented path traversal protection
- [x] Implemented Excel formula injection prevention
- [x] Implemented file validation enhancements
- [x] Added CSV size validation
- [x] Added integrity checking functions
- [x] Added security event logging

### 🔄 To Integrate (Manual Steps Required)

#### 1. Update `gui/app.py` - Attachment Handling

**Location**: Lines 1376-1403

**Current Code**:
```python
def add_attachments(self):
    files = filedialog.askopenfilenames(...)
    for f in files:
        ext = Path(f).suffix.lower()
        if ext in BLOCKED_EXTS:
            messagebox.showerror("Blocked", f"Blocked file type: {ext}")
            continue
        if ext not in ALLOWED_ATTACHMENT_EXTS:
            messagebox.showerror("Not Allowed", f"Not an allowed attachment type: {ext}")
            continue
        poam_id = self._current_poam_id()
        target_dir = Path("reports") / "attachments" / poam_id  # ⚠️ VULNERABLE
        dest = target_dir / Path(f).name  # ⚠️ VULNERABLE
        shutil.copy2(f, dest)
```

**Secure Implementation**:
```python
def add_attachments(self):
    from core.security_utils import (
        validate_attachment_file, 
        sanitize_poam_id, 
        sanitize_filename,
        log_security_event
    )
    
    files = filedialog.askopenfilenames(title="Add Attachments", filetypes=[
        ("Allowed", "*.pdf;*.png;*.jpg;*.jpeg;*.eml;*.msg"),
        ("PDF", "*.pdf"),
        ("Images", "*.png;*.jpg;*.jpeg"),
        ("Mail", "*.eml;*.msg"),
    ])
    
    for f in files:
        filepath = Path(f)
        
        # SECURITY: Validate file
        is_valid, error_msg = validate_attachment_file(filepath)
        if not is_valid:
            log_security_event("ATTACHMENT_REJECTED", {
                "file": filepath.name,
                "reason": error_msg
            })
            messagebox.showerror("Invalid File", error_msg)
            continue
        
        # Get POA&M ID
        poam_id = self._current_poam_id()
        if not poam_id:
            messagebox.showwarning("No Selection", "Select a POA&M row first.")
            return
        
        # SECURITY: Sanitize POA&M ID to prevent path traversal
        safe_poam_id = sanitize_poam_id(poam_id)
        
        # SECURITY: Sanitize filename
        safe_filename = sanitize_filename(filepath.name)
        
        # Create target directory
        target_dir = Path("reports") / "attachments" / safe_poam_id
        target_dir.mkdir(parents=True, exist_ok=True)
        
        dest = target_dir / safe_filename
        
        try:
            shutil.copy2(f, dest)
            self.attach_list.insert(tk.END, str(dest))
            
            # Log successful attachment
            log_security_event("ATTACHMENT_ADDED", {
                "poam_id": safe_poam_id,
                "file": safe_filename,
                "size": filepath.stat().st_size
            }, level="INFO")
            
        except Exception as e:
            log_security_event("ATTACHMENT_COPY_FAILED", {
                "file": filepath.name,
                "error": str(e)
            })
            messagebox.showerror("Copy Failed", f"Could not copy file:\n{e}")
```

---

#### 2. Update `core/original_processor.py` - Excel Export

**Location**: Lines 875-884 (write_excel_report function)

**Current Code**:
```python
for _, row in poam_display_df.iterrows():
    excel_row = []
    for col in headers:
        val = row.get(col)
        if pd.isna(val) or val is None:
            excel_row.append("")
        else:
            excel_row.append(val)  # ⚠️ VULNERABLE to formula injection
    ws.append(excel_row)
```

**Secure Implementation**:
```python
from core.security_utils import sanitize_excel_value

for _, row in poam_display_df.iterrows():
    excel_row = []
    for col in headers:
        val = row.get(col)
        if pd.isna(val) or val is None:
            excel_row.append("")
        else:
            # SECURITY: Sanitize to prevent Excel formula injection
            excel_row.append(sanitize_excel_value(val))
    ws.append(excel_row)
```

**Also apply to Asset Detail sheet** (around line 993-1000):
```python
for _, row in asset_df.iterrows():
    excel_row2 = []
    for col in headers2:
        val = row.get(col)
        if pd.isna(val) or val is None:
            excel_row2.append("")
        else:
            # SECURITY: Sanitize to prevent Excel formula injection
            excel_row2.append(sanitize_excel_value(val))
    ws2.append(excel_row2)
```

---

#### 3. Update `core/original_processor.py` - CSV Loading

**Location**: Lines 216-221 (read_csv function)

**Add CSV size validation**:
```python
from core.security_utils import validate_csv_size, log_security_event

def read_csv(path: Path) -> Tuple[pd.DataFrame, Dict[str, str]]:
    """Read CSV with security validation."""
    
    # SECURITY: Validate CSV file size
    is_valid, error_msg = validate_csv_size(path)
    if not is_valid:
        log_security_event("CSV_SIZE_REJECTED", {
            "file": path.name,
            "reason": error_msg
        })
        raise ValueError(f"CSV validation failed: {error_msg}")
    
    # Log CSV access
    log_security_event("CSV_LOADED", {
        "file": path.name,
        "size": path.stat().st_size
    }, level="INFO")
    
    header_row = detect_header_row(path)
    df = pd.read_csv(path, header=header_row, engine="python", sep=",", on_bad_lines="skip")
    src_map = {normalize_name(c): c for c in df.columns}
    return df, src_map
```

---

#### 4. Update `core/original_processor.py` - Snapshot Loading

**Location**: Lines 87-100 (load_latest_snapshot function)

**Add schema validation**:
```python
from core.security_utils import validate_snapshot_schema, log_security_event

def load_latest_snapshot() -> Dict[str, Dict]:
    """Load the latest JSON snapshot with validation."""
    try:
        d = _baselines_dir()
        snaps = sorted([p for p in d.glob('*.json')], key=lambda p: p.name)
        logger.info(f"Searching latest baseline in: {d} (found {len(snaps)} snapshots)")
        
        if not snaps:
            return {}
        
        latest = snaps[-1]
        logger.info(f"Loading latest baseline snapshot: {latest.name}")
        
        snapshot = json.loads(latest.read_text(encoding='utf-8'))
        
        # SECURITY: Validate snapshot schema
        is_valid, error_msg = validate_snapshot_schema(snapshot)
        if not is_valid:
            log_security_event("SNAPSHOT_SCHEMA_INVALID", {
                "file": latest.name,
                "reason": error_msg
            })
            logger.warning(f"Snapshot schema validation failed: {error_msg}")
            return {}
        
        log_security_event("SNAPSHOT_LOADED", {
            "file": latest.name,
            "groups": len(snapshot)
        }, level="INFO")
        
        return snapshot
        
    except Exception as e:
        logger.warning(f"Could not load latest snapshot: {e}")
        return {}
```

---

#### 5. Add Import Statement to `gui/app.py`

**Location**: Top of file (around line 10-20)

**Add**:
```python
# Security utilities
from core.security_utils import (
    sanitize_poam_id,
    sanitize_filename,
    validate_attachment_file,
    log_security_event
)
```

---

#### 6. Add Import Statement to `core/original_processor.py`

**Location**: Top of file (around line 10-45)

**Add**:
```python
from .security_utils import (
    sanitize_excel_value,
    validate_csv_size,
    validate_snapshot_schema,
    log_security_event
)
```

---

## Testing the Security Fixes

### Test 1: Path Traversal Protection

```python
# Test sanitization
from core.security_utils import sanitize_poam_id

# Should sanitize dangerous paths
assert sanitize_poam_id("../../etc/passwd") == "______etc_passwd"
assert sanitize_poam_id("FECCI-001-2024") == "FECCI-001-2024"
assert sanitize_poam_id("../../../root") == "________root"
```

### Test 2: Excel Formula Injection Prevention

```python
from core.security_utils import sanitize_excel_value

# Should prefix formula characters
assert sanitize_excel_value("=1+1") == "'=1+1"
assert sanitize_excel_value("+CALC()") == "'+CALC()"
assert sanitize_excel_value("-2+2") == "'-2+2"
assert sanitize_excel_value("@SUM(A1:A10)") == "'@SUM(A1:A10)"
assert sanitize_excel_value("Normal text") == "Normal text"
```

### Test 3: File Validation

```python
from pathlib import Path
from core.security_utils import validate_attachment_file

# Create test file
test_pdf = Path("test.pdf")
test_pdf.write_bytes(b"PDF content")

is_valid, msg = validate_attachment_file(test_pdf)
assert is_valid == True

# Test blocked extension
test_exe = Path("malware.exe")
test_exe.write_bytes(b"EXE content")

is_valid, msg = validate_attachment_file(test_exe)
assert is_valid == False
assert "Blocked" in msg

# Cleanup
test_pdf.unlink()
test_exe.unlink()
```

### Test 4: CSV Size Validation

```python
from core.security_utils import validate_csv_size

# Test with actual CSV
csv_path = Path("test_data.csv")
is_valid, msg = validate_csv_size(csv_path)
assert is_valid == True
```

---

## Deployment Steps

### 1. Backup Current Code
```bash
cd "/Users/jleepe/cascadeprojects/poam tool"
cp -r . ../poam_tool_backup_$(date +%Y%m%d_%H%M%S)
```

### 2. Run Tests
```bash
python3 -m pytest core/security_utils.py -v
```

### 3. Apply Code Changes
- Manually integrate the code changes listed above
- Use the MultiEdit tool or Edit tool for each file

### 4. Verify Functionality
```bash
python3 smoke_test.py
```

### 5. Test Security Features
- Try loading a large CSV (should reject if > 100MB)
- Try adding an .exe file as attachment (should reject)
- Try creating POA&M with formula in cell (should be sanitized)

---

## Rollback Plan

If issues occur:
```bash
# Restore from backup
cd "/Users/jleepe/cascadeprojects/poam tool"
cp -r ../poam_tool_backup_YYYYMMDD_HHMMSS/* .
```

Or use baseline files:
- `gui/app_PRODUCTION_BASELINE.py`
- `core/original_processor_baseline_20251007_0706.py`

---

## Security Event Log Monitoring

After implementation, monitor security events:

```bash
# View security events in log
grep "SECURITY_EVENT" reports/poam-tool.log

# Common events to monitor:
# - ATTACHMENT_REJECTED: Blocked file uploads
# - CSV_SIZE_REJECTED: Large CSV files rejected
# - SNAPSHOT_SCHEMA_INVALID: Corrupted baseline files
# - ATTACHMENT_ADDED: Successful file uploads (audit trail)
```

---

## Performance Impact

**Expected Impact**: Minimal
- Path sanitization: < 1ms per operation
- Excel value sanitization: < 1ms per cell
- File validation: < 10ms per file
- CSV size check: < 5ms (stat call only)

**Total overhead**: < 1% for typical workloads

---

## Compliance Status After Implementation

### Before Fixes:
- **OWASP Rating**: B+ (Good)
- **Critical Issues**: 0
- **High Issues**: 3
- **Medium Issues**: 3

### After Fixes:
- **OWASP Rating**: A- (Excellent)
- **Critical Issues**: 0
- **High Issues**: 0
- **Medium Issues**: 3 (optional enhancements)

---

## Next Steps (Optional - Medium Priority)

1. **Add Log Rotation**
   ```python
   from logging.handlers import RotatingFileHandler
   handler = RotatingFileHandler('reports/poam-tool.log', maxBytes=10*1024*1024, backupCount=5)
   ```

2. **Add Dependency Scanning to CI/CD**
   ```bash
   pip install pip-audit
   pip-audit
   ```

3. **Add Data Encryption** (if processing classified data)
   ```python
   from cryptography.fernet import Fernet
   # Encrypt snapshots before saving
   ```

---

**Implementation Guide Version**: 1.0  
**Last Updated**: October 7, 2025  
**Status**: Ready for integration

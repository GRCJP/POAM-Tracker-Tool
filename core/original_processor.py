"""
Enhanced CSV processor for POA&M Vulnerability Scan Tool
Preserves the original CSV parsing behavior while adding:
- Enhanced SI-2 control mapping
- Richer finding descriptions
- Grouping of similar findings by application
Generates a single-sheet Excel report named "POA&M".
"""

import pandas as pd
import re
import os
import json
import hashlib
from pathlib import Path
from datetime import datetime, timedelta
from typing import Tuple, Dict, List, Optional
import logging
from openpyxl import Workbook
from openpyxl.styles import PatternFill, Font, Alignment
from openpyxl import load_workbook

from .config import (
    SYSTEM_CODE, SLA_DAYS, CSV_COLUMNS, SEVERITY_COLORS, 
    DATE_FORMATS, APPLICATION_GROUPS, VULNERABILITY_KEYWORDS, STATUS_RULES,
    POC_ASSIGNMENTS, DEFAULT_SOURCE, DEFAULT_RESOURCES
)
from .validators import (
    ValidationError,
    validate_csv_file, validate_required_columns, validate_dataframe_not_empty,
    validate_severity_value, validate_date_value, validate_output_directory,
    safe_get_value, log_processing_stats, handle_processing_error
)
from .grouping_helpers import (
    normalize_operating_system, get_major_os_category, extract_vulnerability_pattern,
    get_consolidated_os_list, assign_poc_by_os, determine_application_group,
    extract_application_name
)
from .poam_builder import (
    generate_poam_id, parse_poam_sequence, determine_next_sequence,
    determine_group_severity, calculate_sla_due_date, determine_status,
    create_milestones, build_poam_row
)
from .security_utils import (
    sanitize_excel_value, validate_csv_size, validate_snapshot_schema,
    log_security_event
)
from .canon import (
    normalize_product, extract_primary_ids, extract_required_version,
    make_canonical_key, templated_title, qa_emit
)
from .qa_outputs import generate_all_qa_outputs

# Setup logging (console + file under reports/poam-tool.log)
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
_console = logging.StreamHandler()
_console.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
if not any(isinstance(h, logging.StreamHandler) for h in logger.handlers):
    logger.addHandler(_console)

# Debug toggle (set POAM_DEBUG=1 to enable extra logs)
POAM_DEBUG = os.environ.get("POAM_DEBUG", "0") in ("1", "true", "True")

# Schema mappings for different scanner formats
SCHEMA_MAPPINGS = {
    # Asset identifiers (required - at least one must be present)
    'asset_name': ['dns', 'hostname', 'host', 'asset_name', 'asset name', 'asset', 'resource', 'system_name', 'computer_name'],
    'asset_ip': ['ip', 'ip_address', 'ipaddress', 'ip address', 'host_ip', 'asset_ip', 'asset_ipv4', 'asset ipv4'],
    
    # Vulnerability identifiers
    'title': ['title', 'vulnerability', 'vuln_title', 'finding', 'issue', 'vulnerability_title'],
    'qid': ['qid', 'qualys_id', 'vuln_id', 'vulnerability_id', 'id'],
    'cve': ['cve', 'cve_id', 'cve_ids', 'cves'],
    'plugin_id': ['plugin_id', 'pluginid', 'plugin', 'nessus_id'],
    
    # Severity
    'severity': ['severity', 'risk', 'priority', 'level', 'criticality'],
    
    # Dates
    'first_detected': ['first_detected', 'first_found', 'first_seen', 'discovered', 'initial_detection'],
    'last_detected': ['last_detected', 'last_found', 'last_seen', 'last_observed'],
    
    # Additional info
    'description': ['description', 'details', 'summary', 'vuln_description', 'finding_description'],
    'solution': ['solution', 'remediation', 'fix', 'mitigation', 'recommendation'],
    'port': ['port', 'service_port', 'network_port'],
    'protocol': ['protocol', 'service_protocol'],
}

# QA report list (global for this processing run)
QA_REPORT = []

def _ensure_file_logger():
    try:
        base = Path(__file__).resolve().parents[1]
        reports = base / 'reports'
        reports.mkdir(exist_ok=True)
        log_path = reports / 'poam-tool.log'
        fh = logging.FileHandler(log_path, encoding='utf-8')
        fh.setLevel(logging.INFO)
        fh.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(name)s - %(message)s'))
        # Avoid duplicate file handlers
        if not any(isinstance(h, logging.FileHandler) and getattr(h, 'baseFilename', '') == str(log_path) for h in logger.handlers):
            logger.addHandler(fh)
    except Exception:
        pass

_ensure_file_logger()


# ----------------------- Baseline utilities -----------------------
def _baselines_dir() -> Path:
    base = Path(__file__).resolve().parents[1]
    d = base / 'reports' / 'baselines'
    d.mkdir(parents=True, exist_ok=True)
    return d


def _stable_poam_id(group_key: str, year: int) -> str:
    """Create a stable POA&M ID from group_key and year using short hash."""
    h = hashlib.sha1(group_key.encode('utf-8')).hexdigest()[:6].upper()
    return f"{SYSTEM_CODE}-{h}-{year}"


def load_latest_snapshot() -> Dict[str, Dict]:
    """Load the latest JSON snapshot from reports/baselines with validation. Returns {} if none."""
    try:
        d = _baselines_dir()
        snaps = sorted([p for p in d.glob('*.json')], key=lambda p: p.name)
        logger.info(f"Searching latest baseline in: {d} (found {len(snaps)} snapshots)")
        if not snaps:
            return {}
        latest = snaps[-1]
        logger.info(f"Loading latest baseline snapshot: {latest.name}")
        snapshot = json.loads(latest.read_text(encoding='utf-8'))
        
        # SECURITY: Validate snapshot schema to prevent loading tampered data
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


def load_snapshot_file(path: Path) -> Dict[str, Dict]:
    """Load a specific JSON snapshot file. Returns {} if problem."""
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except Exception as e:
        logger.warning(f"Could not load snapshot file {path}: {e}")
        return {}

def load_snapshot_from_workbook(path: Path) -> Dict[str, Dict]:
    """Load a snapshot dict from an edited POA&M workbook (.xlsx), using the 'POA&M' sheet.
    Snapshot fields preserved: poam_id, group_key, finding_status, risk_level, initial_scheduled_completion_date.
    Rows missing a Group Key will be skipped (helper extras are required).
    """
    snap: Dict[str, Dict] = {}
    try:
        wb = load_workbook(filename=path, data_only=True)
        if 'POA&M' not in wb.sheetnames:
            logger.warning(f"Workbook {path} does not contain 'POA&M' sheet")
            return {}
        ws = wb['POA&M']
        # Map headers to column indices
        headers = [str(c.value).strip() if c.value is not None else '' for c in next(ws.iter_rows(min_row=1, max_row=1))[0:ws.max_column]]
        def col_idx(name: str) -> int:
            try:
                return headers.index(name)
            except ValueError:
                return -1
        idx_poam = col_idx('Finding Identifier')
        idx_status = col_idx('Finding Status')
        idx_risk = col_idx('Risk Level')
        idx_init = col_idx('Initial Scheduled Completion Date')
        idx_group = col_idx('Group Key')
        if idx_group < 0 or idx_poam < 0:
            logger.warning(f"Workbook {path} missing required columns 'Finding Identifier' or 'Group Key'")
            return {}
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
            try:
                gk = str(row[idx_group].value).strip() if row[idx_group].value is not None else ''
                if not gk:
                    continue
                poam_id = str(row[idx_poam].value).strip() if row[idx_poam].value is not None else ''
                status = str(row[idx_status].value).strip() if (idx_status >= 0 and row[idx_status].value is not None) else 'Ongoing / In Process'
                risk = str(row[idx_risk].value).strip() if (idx_risk >= 0 and row[idx_risk].value is not None) else 'Moderate'
                init_date = str(row[idx_init].value).strip() if (idx_init >= 0 and row[idx_init].value is not None) else ''
                snap[gk] = {
                    'poam_id': poam_id,
                    'group_key': gk,
                    'finding_status': status,
                    'risk_level': risk,
                    'initial_scheduled_completion_date': init_date,
                }
            except Exception:
                continue
    except Exception as e:
        logger.warning(f"Could not load snapshot from workbook {path}: {e}")
        return {}
    return snap


def save_snapshot(snapshot: Dict[str, Dict]) -> Optional[Path]:
    """Save snapshot JSON with timestamp filename. Returns path or None."""
    try:
        d = _baselines_dir()
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        p = d / f'snapshot_{ts}.json'
        p.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding='utf-8')
        logger.info(f"Baseline snapshot saved: {p}")
        # Prune old snapshots, keep only the latest 8 by name sort
        try:
            snaps = sorted([f for f in d.glob('*.json')], key=lambda x: x.name)
            if len(snaps) > 8:
                for old in snaps[:-8]:
                    try:
                        old.unlink()
                        logger.info(f"Pruned old snapshot: {old.name}")
                    except Exception:
                        pass
        except Exception:
            pass
        return p
    except Exception as e:
        logger.warning(f"Could not save snapshot: {e}")
        return None

def export_snapshot_from_workbook(workbook_path: Path) -> Optional[Path]:
    """Create and save a JSON snapshot from a POA&M workbook (.xlsx). Returns the saved path or None."""
    try:
        snap = load_snapshot_from_workbook(workbook_path)
        if not snap:
            raise ValueError("No snapshot data could be extracted from workbook")
        saved = save_snapshot(snap)
        return saved
    except Exception as e:
        logger.warning(f"Failed to export snapshot from workbook {workbook_path}: {e}")
        return None


def normalize_name(name: str) -> str:
    """Exact normalization logic as required (preserve behavior)."""
    import re
    return re.sub(r'[^a-z0-9]+', '_', str(name).strip().lower())


def map_csv_schema(df: pd.DataFrame, csv_filename: str) -> Dict[str, str]:
    """
    Deterministically map CSV columns to standard schema.
    Raises ValueError if asset columns cannot be mapped (BLOCKER).
    
    Args:
        df: DataFrame with CSV data
        csv_filename: Name of CSV file (for error messages)
        
    Returns:
        Dictionary mapping standard names to actual column names
        
    Raises:
        ValueError: If no asset identifier column can be mapped
    """
    column_map = {}
    df_columns_lower = {col.lower().strip(): col for col in df.columns}
    
    # Try to map each standard field
    for standard_name, possible_names in SCHEMA_MAPPINGS.items():
        for possible in possible_names:
            if possible.lower() in df_columns_lower:
                column_map[standard_name] = df_columns_lower[possible.lower()]
                break
    
    # CRITICAL: At least one asset identifier must be present
    has_asset_name = 'asset_name' in column_map
    has_asset_ip = 'asset_ip' in column_map
    
    if not has_asset_name and not has_asset_ip:
        error_msg = (
            f"BLOCKER: No asset identifier column found in {csv_filename}. "
            f"Expected one of: {SCHEMA_MAPPINGS['asset_name']} or {SCHEMA_MAPPINGS['asset_ip']}. "
            f"Available columns: {list(df.columns)}"
        )
        qa_emit(QA_REPORT, 'ASSET_MISSING', error_msg, 
                linked_key=csv_filename, severity='BLOCKER',
                recommendation='Add asset column mapping or fix CSV headers')
        raise ValueError(error_msg)
    
    # Log successful mappings
    logger.info(f"Schema mapping for {csv_filename}:")
    for std_name, actual_col in column_map.items():
        logger.info(f"  {std_name} → {actual_col}")
    
    # Warn about missing optional fields
    for std_name in ['title', 'severity', 'description']:
        if std_name not in column_map:
            qa_emit(QA_REPORT, 'COLUMN_MISSING', 
                    f"Optional column '{std_name}' not found in {csv_filename}",
                    linked_key=csv_filename, severity='WARNING',
                    recommendation=f'Consider adding {std_name} column for better analysis')
    
    return column_map


def detect_header_row(path: Path, keywords=("QID","Title","Severity","CVE")) -> int:
    """Detect header row, handling metadata rows and checking if headers actually exist."""
    with open(path, "r", errors="ignore") as f:
        lines = f.readlines()[:30]  # Check more lines for metadata
        for i, line in enumerate(lines):
            # Skip empty lines
            if not line.strip():
                continue
            
            # Skip ORGDATA metadata rows (Qualys exports sometimes have these)
            first_col = line.split(',')[0].strip().strip('"').strip("'")
            if first_col.startswith('ORGDATA'):
                logger.info(f"Skipping ORGDATA metadata row at line {i}")
                continue
                
            # Check if this line has header keywords
            hits = sum(1 for kw in keywords if kw.lower() in line.lower())
            if hits >= 2:
                # If first column is a known header name, it's headers
                first_col_upper = first_col.upper()
                if first_col_upper in ["QID", "QUALYS ID", "VULN ID", "ID", "CVE", "TITLE", "SEVERITY"] or first_col == "CVE":
                    logger.info(f"Found header row at line {i}: {first_col}")
                    return i
                    
                # If first column is numeric or a CVE ID, it's data not headers
                if first_col.isdigit() or first_col.startswith('CVE-'):
                    logger.info(f"Row {i} has keyword matches but first column '{first_col}' is data - no headers present")
                    return -1  # Signal that there are no headers
                    
                # Otherwise, assume it's headers
                logger.info(f"Found header row at line {i}")
                return i
                
    logger.info("No header row detected")
    return 0


def read_csv(path: Path) -> Tuple[pd.DataFrame, Dict[str, str]]:
    """Read CSV with security validation: detect header, read, return df and src_map."""
    # SECURITY: Validate CSV file size to prevent DoS
    is_valid, error_msg = validate_csv_size(path)
    if not is_valid:
        log_security_event("CSV_SIZE_REJECTED", {
            "file": path.name,
            "reason": error_msg
        })
        raise ValueError(f"CSV validation failed: {error_msg}")
    
    # Log CSV access for audit trail
    log_security_event("CSV_LOADED", {
        "file": path.name,
        "size": path.stat().st_size
    }, level="INFO")
    
    # Fix wrapped lines in CSV (lines that don't start with a digit or quote are continuations)
    fixed_path = path.parent / f"fixed_{path.name}"
    try:
        with open(path, 'r', errors='ignore') as infile, open(fixed_path, 'w', encoding='utf-8') as outfile:
            previous_line = ""
            line_num = 0
            for line in infile:
                line_num += 1
                stripped = line.lstrip()
                
                # First few lines (metadata/headers) - always treat as new rows
                if line_num <= 10:
                    if previous_line:
                        outfile.write(previous_line + '\n')
                    previous_line = line.rstrip('\n\r')
                    continue
                
                # If line starts with a digit, quote, or dash (common in data), it's a new row
                if stripped and (stripped[0].isdigit() or stripped[0] in ['"', "'", '-', 'C']) or not previous_line:
                    if previous_line:
                        outfile.write(previous_line + '\n')  # Add newline when writing complete line
                    previous_line = line.rstrip('\n\r')
                else:
                    # Continuation of previous line
                    previous_line += ' ' + line.rstrip('\n\r')  # Add space between wrapped parts
            if previous_line:
                outfile.write(previous_line + '\n')
        
        # Use fixed file for processing
        process_path = fixed_path
        logger.info(f"Fixed wrapped lines in CSV")
    except Exception as e:
        logger.warning(f"Could not fix wrapped lines: {e}, using original file")
        process_path = path
    
    header_row = detect_header_row(process_path)
    logger.info(f"Header row detection returned: {header_row}")
    
    # If no header detected (returns -1 or 0 with numeric first value), assign default column names
    if header_row == -1 or header_row == 0:
        # Peek at first row to see if it's data or headers
        with open(process_path, 'r', errors='ignore') as f:
            first_line = f.readline().strip()
            # If first value is numeric (like QID), it's data not headers
            first_value = first_line.split(',')[0].strip().strip('"').strip("'")
            logger.info(f"Checking first value: '{first_value}' (isdigit: {first_value.isdigit()})")
            
            if (header_row == -1) or (first_value and first_value.isdigit()):
                logger.info("No headers detected - assigning default column names based on Qualys format")
                # Read without headers and assign standard Qualys column names
                df = pd.read_csv(process_path, header=None, engine="python", sep=",", on_bad_lines="skip")
                # Standard Qualys column order: QID, Title, Severity, CVE, Description, Asset Name, IP, First Detected, Last Detected, Solution
                default_columns = ["QID", "Title", "Severity", "CVE", "CVE-Description", "Asset Name", "Asset IPV4", "First Detected", "Last Detected", "Solution"]
                # Assign column names based on how many columns we have
                for i in range(min(len(df.columns), len(default_columns))):
                    df.rename(columns={df.columns[i]: default_columns[i]}, inplace=True)
                # Any extra columns get generic names
                for i in range(len(default_columns), len(df.columns)):
                    df.rename(columns={df.columns[i]: f"Column_{i+1}"}, inplace=True)
                src_map = {normalize_name(c): c for c in df.columns}
                logger.info(f"Assigned columns: {list(df.columns)}")
                return df, src_map
    
    df = pd.read_csv(process_path, header=header_row, engine="python", sep=",", on_bad_lines="skip")
    src_map = {normalize_name(c): c for c in df.columns}
    
    # NEW: Apply schema mapping
    try:
        column_map = map_csv_schema(df, path.name)
        # Store column map in src_map for later use
        src_map['_column_map'] = column_map
    except ValueError as e:
        # BLOCKER error - cannot proceed without asset columns
        logger.error(f"Schema mapping failed: {e}")
        raise
    
    return df, src_map


def normalize_dataframe(df: pd.DataFrame, src_map: Dict[str, str]) -> pd.DataFrame:
    """Resilient column resolver and standardization pipeline on top of original read_csv."""
    out = pd.DataFrame()
    for col in CSV_COLUMNS:
        key = normalize_name(col)
        if key in src_map:
            out[col] = df[src_map[key]]
        else:
            # try aliases
            for alias in get_alternative_column_names(col):
                akey = normalize_name(alias)
                if akey in src_map:
                    out[col] = df[src_map[akey]]
                    break
            if col not in out.columns:
                out[col] = ""

    # Normalize core fields
    if "Severity" in out.columns:
        out["Severity"] = out["Severity"].apply(normalize_severity)
    for dc in ["First Detected","Last Detected"]:
        if dc in out.columns:
            out[dc] = out[dc].apply(lambda v: parse_date(v, default=datetime.now().date()))
    for bc in ["Ignored","False Positive"]:
        if bc in out.columns:
            out[bc] = out[bc].apply(parse_boolean)
    # TruRisk handling: ensure we have a TruRisk Score column, even if source header varies
    if "TruRisk Score" in out.columns:
        out["TruRisk Score"] = out["TruRisk Score"].apply(parse_trurisk)
    else:
        # Try to auto-detect any column that contains 'trurisk' and 'score'
        try:
            candidates = []
            for raw_col in df.columns:
                n = normalize_name(raw_col)
                if 'trurisk' in n and 'score' in n:
                    candidates.append(raw_col)
            if candidates:
                chosen = candidates[0]
                out["TruRisk Score"] = df[chosen].apply(parse_trurisk)
                try:
                    logger.info(f"[TRURISK-COLUMN] Using '{chosen}' as TruRisk Score source")
                except Exception:
                    pass
            else:
                # Fallback to CVSS Rating as a proxy if available
                if "CVSS Rating" in out.columns:
                    out["TruRisk Score"] = out["CVSS Rating"].apply(parse_trurisk)
                    try:
                        logger.info("[TRURISK-COLUMN] Falling back to 'CVSS Rating' as TruRisk Score source")
                    except Exception:
                        pass
                else:
                    out["TruRisk Score"] = 0.0
        except Exception:
            out["TruRisk Score"] = 0.0

    # Host identifier
    out["Host"] = out.apply(lambda r: get_host_identifier(r), axis=1)
    return out


def get_alternative_column_names(column: str) -> List[str]:
    """Get alternative column names for flexible mapping."""
    alternatives = {
        "Asset IPV4": ["Asset IP", "IP Address", "IP", "Host IP", "IPV4", "IPv4 Address"],
        "Asset Name": ["Hostname", "Host Name", "Computer Name", "Asset"],
        "DNS": ["DNS Name", "FQDN", "DNS Hostname"],
        "NetBIOS": ["NetBIOS Name", "Computer Name"],
        "First Detected": ["First Found", "Initial Detection", "First Detec"],
        "Last Detected": ["Last Found", "Latest Detection", "Last Seen", "Last Detec"],
        "CVE-Description": ["CVE Description", "Description", "CVE-Descr", "CVE Descr"],
        "Type Detected": ["Detection Type", "Vuln Type"],
        "TruRisk Score": ["TruRisk", "Risk Score", "CVSS Score", "TruRisk Sc"],
        "CVSS Rating": ["CVSS", "CVSS Base", "Base Score"],
        "Asset Tags": ["Asset Tag", "Tags"],
        "Operating System": ["Operating", "OS"]
    }
    return alternatives.get(column, [])


def clean_and_convert_data(df: pd.DataFrame) -> pd.DataFrame:
    """Deprecated: kept for backward compatibility (use read_csv pipeline)."""
    return df


def normalize_severity(severity) -> str:
    """Normalize severity values to standard format.
    
    Mapping:
    5 -> Critical
    4 -> High
    3 -> Moderate
    2 -> Low
    1 -> Informational
    """
    if pd.isna(severity):
        return "Moderate"
    
    severity_str = str(severity).strip().lower()
    
    severity_map = {
        "5": "Critical", "critical": "Critical",
        "4": "High", "high": "High",
        "3": "Moderate", "moderate": "Moderate", "medium": "Moderate",
        "2": "Low", "low": "Low",
        "1": "Informational", "info": "Informational", "informational": "Informational"
    }
    
    return severity_map.get(severity_str, severity_str.capitalize())


def parse_date(date_val, default=None):
    """Parse date using multiple format attempts."""
    if pd.isna(date_val) or str(date_val).strip() == "":
        return default or datetime.now().date()
    
    date_str = str(date_val).strip()
    
    # Try each format in order
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(date_str, fmt).date()
        except ValueError:
            continue
    
    # Fallback to pandas parsing
    try:
        return pd.to_datetime(date_val, errors="coerce").date()
    except Exception:
        logger.warning(f"Could not parse date: {date_val}")
        return default or datetime.now().date()


def parse_boolean(value) -> bool:
    """Parse boolean values from various string representations."""
    if pd.isna(value):
        return False
    
    value_str = str(value).strip().lower()
    return value_str in {"1", "true", "yes", "y", "on"}

def parse_trurisk(value) -> float:
    """Parse TruRisk field that may contain decorations like '523/1000', '523 (High)', or commas.
    Returns 0.0 on failure.
    """
    try:
        if pd.isna(value) or value is None:
            return 0.0
        s = str(value).strip()
        if not s:
            return 0.0
        # Extract first float-like number
        import re
        m = re.search(r"([0-9]+(?:\.[0-9]+)?)", s.replace(",", ""))
        if m:
            return float(m.group(1))
        # Fallback numeric cast
        return float(s)
    except Exception:
        return 0.0


def get_host_identifier(row) -> str:
    """Get the best available host identifier from the row."""
    asset_name = str(row.get("Asset Name", "")).strip()
    asset_ip = str(row.get("Asset IPV4", "")).strip()
    dns_name = str(row.get("DNS", "")).strip()
    
    # Prefer DNS name, then asset name, then IP
    return dns_name or asset_name or asset_ip or "Unknown"


# normalize_operating_system and get_major_os_category moved to grouping_helpers.py


# extract_vulnerability_pattern, get_consolidated_os_list, and assign_poc_by_os moved to grouping_helpers.py


def determine_control_mapping(title: str, description: str = "") -> tuple[str, str]:
    """Implement required SI-2 mapping logic exactly."""
    combined_text = f"{title} {description}".lower()
    si2_keywords = [
        "patch","update","upgrade","vulnerability","cve","advisory",
        "kernel","apache","mysql","java","windows","linux"
    ]
    for kw in si2_keywords:
        if kw in combined_text:
            return "SI", "SI-2"
    return "SI", "SI-2"  # default fallback


def enhanced_finding_description(row) -> str:
    """Implement required description logic with truncation to 800 chars."""
    title = str(row.get("Title", "")).strip()
    cve_desc = str(row.get("CVE-Description", "")).strip()
    results = str(row.get("Results", "")).strip()

    description = cve_desc if (cve_desc and cve_desc.lower() not in ["nan","none",""]) else title

    if results and len(results) > 50:
        import re
        results_clean = re.sub(r'<[^>]+>', '', results)
        description += f" Technical Details: {results_clean[:300]}..."
    return description[:800]


def group_by_canonical_key(df: pd.DataFrame, column_map: Dict[str, str]) -> Dict[str, Dict]:
    """
    NEW: Group vulnerabilities by canonical key (product::primary_id::version).
    This provides stable, version-aware grouping that prevents duplicates.
    
    Args:
        df: DataFrame with vulnerability data
        column_map: Schema mapping from map_csv_schema()
        
    Returns:
        Dictionary of grouped vulnerabilities keyed by canonical_key
    """
    groups = {}
    
    for idx, row in df.iterrows():
        # Extract fields using column map
        title = str(row.get(column_map.get('title', 'Title'), "")).strip()
        description = str(row.get(column_map.get('description', 'Description'), "")).strip()
        
        # Get asset identifiers
        asset_name = str(row.get(column_map.get('asset_name', 'Asset Name'), "")).strip()
        asset_ip = str(row.get(column_map.get('asset_ip', 'Asset IPV4'), "")).strip()
        asset_id = asset_name or asset_ip or f"unknown_{idx}"
        
        # Extract canonical components
        product = normalize_product(title)
        primary_ids = extract_primary_ids(title, description)
        required_version = extract_required_version(f"{title} {description}")
        
        # Generate canonical key and templated title
        canonical_key = make_canonical_key(product, primary_ids, required_version)
        template_title = templated_title(product, primary_ids, required_version)
        
        # Check for low signal (no CVE/QID extracted) - use original title as fallback
        if not primary_ids or primary_ids[0] == "UNKNOWN":
            # Use original title instead of "Product UNKNOWN"
            template_title = title[:150]  # Use first 150 chars of original title
            qa_emit(QA_REPORT, 'TITLE_LOW_SIGNAL',
                    f"Could not extract vulnerability ID from: {title[:100]}",
                    linked_key=canonical_key, severity='INFO',
                    recommendation='Using original title - consider adding CVE/QID for better tracking')
        
        # Initialize group if new
        if canonical_key not in groups:
            groups[canonical_key] = {
                "canonical_key": canonical_key,
                "templated_title": template_title,
                "product": product,
                "primary_ids": primary_ids,
                "required_version": required_version or "n/a",
                "vulnerabilities": [],
                "assets": [],
                "asset_set": set(),  # For deduplication
                "severity_counts": {"Critical": 0, "High": 0, "Moderate": 0, "Low": 0},
                "first_detected": None,
                "last_detected": None,
                "raw_titles": set(),  # Preserve original scanner titles
                "operating_systems": set(),
                # Compatibility fields for old POA&M builder
                "control_family": "SI",  # Default to System and Information Integrity
                "control_id": "SI-2",  # Flaw Remediation
            }
        
        # Get severity and normalize it
        raw_severity = str(row.get(column_map.get('severity', 'Severity'), "Moderate")).strip()
        severity = normalize_severity(raw_severity)
        
        # Ensure it's a valid severity level
        if severity not in groups[canonical_key]["severity_counts"]:
            severity = "Moderate"  # Default for unknown severities
        
        # Add vulnerability details
        vuln_detail = {
            "asset_name": asset_name,
            "asset_ip": asset_ip,
            "asset_id": asset_id,
            "title": title,
            "qid": str(row.get(column_map.get('qid', 'QID'), "")).strip(),
            "cve": str(row.get(column_map.get('cve', 'CVE'), "")).strip(),
            "severity": severity,
            "operating_system": str(row.get(column_map.get('os', 'OS'), "")).strip(),
            "first_detected": str(row.get(column_map.get('first_detected', 'First Detected'), "")).strip(),
            "last_detected": str(row.get(column_map.get('last_detected', 'Last Detected'), "")).strip(),
            "description": description[:500],  # Truncate for storage
            "solution": str(row.get(column_map.get('solution', 'Solution'), "")).strip()[:500],
        }
        
        groups[canonical_key]["vulnerabilities"].append(vuln_detail)
        
        # Count severity for every vulnerability instance (for proper severity determination)
        groups[canonical_key]["severity_counts"][severity] += 1
        
        # Update group metadata (only if asset not already counted)
        if asset_id not in groups[canonical_key]["asset_set"]:
            groups[canonical_key]["assets"].append(vuln_detail)
            groups[canonical_key]["asset_set"].add(asset_id)
        
        # Track dates (convert to datetime objects for comparison)
        first_det = vuln_detail["first_detected"]
        last_det = vuln_detail["last_detected"]
        
        # Parse dates if they're strings
        from datetime import datetime
        try:
            if first_det and isinstance(first_det, str):
                first_det_dt = datetime.strptime(first_det, "%m/%d/%Y %H:%M").date()
            elif first_det:
                first_det_dt = first_det
            else:
                first_det_dt = None
                
            if last_det and isinstance(last_det, str):
                last_det_dt = datetime.strptime(last_det, "%m/%d/%Y %H:%M").date()
            elif last_det:
                last_det_dt = last_det
            else:
                last_det_dt = None
        except:
            first_det_dt = None
            last_det_dt = None
        
        if first_det_dt and (not groups[canonical_key]["first_detected"] or first_det_dt < groups[canonical_key]["first_detected"]):
            groups[canonical_key]["first_detected"] = first_det_dt
        
        if last_det_dt and (not groups[canonical_key]["last_detected"] or last_det_dt > groups[canonical_key]["last_detected"]):
            groups[canonical_key]["last_detected"] = last_det_dt
        
        # Preserve raw titles for evidence
        groups[canonical_key]["raw_titles"].add(title)
        
        # Track OS if available
        os_col = column_map.get('operating_system', 'Operating System')
        if os_col in row.index:
            os_val = str(row.get(os_col, "")).strip()
            if os_val:
                groups[canonical_key]["operating_systems"].add(os_val)
    
    # Convert sets to lists for JSON serialization and add compatibility fields
    for key in groups:
        groups[key]["asset_set"] = None  # Remove temp set
        groups[key]["raw_titles"] = list(groups[key]["raw_titles"])
        groups[key]["operating_systems"] = list(groups[key]["operating_systems"])
        groups[key]["asset_count"] = len(groups[key]["assets"])
        
        # Convert assets list to set for old POA&M builder compatibility
        # Old system expects: assets = set of asset IDs
        # New system has: assets = list of asset detail dicts
        asset_ids = set()
        for asset in groups[key]["assets"]:
            if isinstance(asset, dict):
                asset_id = asset.get("asset_id") or asset.get("asset_name") or asset.get("asset_ip")
                if asset_id:
                    asset_ids.add(asset_id)
        groups[key]["assets"] = asset_ids  # Replace list with set for compatibility
    
    logger.info(f"Grouped {len(df)} vulnerabilities into {len(groups)} canonical keys")
    
    return groups


def group_vulnerabilities_by_os_and_title_pattern(df: pd.DataFrame) -> Dict[str, Dict]:
    """
    DEPRECATED: Old grouping function using OS + title pattern.
    Use group_by_canonical_key() instead for stable, version-aware grouping.
    
    This function is kept temporarily for backward compatibility.
    Will be removed in future version.
    
    Group vulnerabilities by Operating System + Title pattern.
    Groups similar vulnerabilities together (e.g., all Office vulnerabilities, all Chrome updates, etc.)
    """
    groups = {}
    
    for _, row in df.iterrows():
        title = str(row.get("Title", "")).strip()
        os_info = str(row.get("Operating System", "")).strip()
        
        # Normalize OS for grouping
        normalized_os = normalize_operating_system(os_info)
        major_os = get_major_os_category(normalized_os)
        
        # Extract vulnerability pattern from title
        vuln_pattern = extract_vulnerability_pattern(title)
        
        # Create group key: Application-first grouping (OS-agnostic for apps)
        # Keep OS-specific grouping ONLY for actual OS patches
        OS_SPECIFIC_PATTERNS = [
            "Windows_Operating_System",
            "Linux_Operating_System",
            "macOS_Operating_System"
        ]
        
        if vuln_pattern in OS_SPECIFIC_PATTERNS:
            # Keep OS prefix for operating system patches
            base_group_key = f"{major_os}_{vuln_pattern}"
        else:
            # Application-first grouping (consolidate across OS platforms)
            base_group_key = vuln_pattern
        
        # Add risk acceptance dimension to group key
        # Split ignored (risk accepted) findings into separate POAMs
        is_ignored = row.get("Ignored", False)
        if is_ignored:
            group_key = f"{base_group_key}_RISK_ACCEPTED"
        else:
            group_key = base_group_key
        
        # Get control mapping info
        group_info = determine_application_group(title)
        
        if group_key not in groups:
            groups[group_key] = {
                "vulnerabilities": [],
                "assets": set(),
                "severity_counts": {"Critical": 0, "High": 0, "Moderate": 0, "Low": 0},
                "control_family": group_info["family"],
                "control_id": group_info["control"],
                "first_detected": row.get("First Detected"),
                "last_detected": row.get("Last Detected"),
                "solution": row.get("Solution", ""),
                "operating_systems": set(),
            
"max_trurisk": 0.0}
        
        # Add vulnerability details (preserve most original CSV columns)
        groups[group_key]["vulnerabilities"].append({
            "title": title,
            "qid": row.get("QID", ""),
            "cve": row.get("CVE", ""),
            "cve_description": row.get("CVE-Description", ""),
            "severity": row.get("Severity", "Moderate"),
            "last_detected": row.get("Last Detected"),
            "first_detected": row.get("First Detected"),
            "status": row.get("Status", ""),
            "asset_name": row.get("Asset Name", ""),
            "asset_ipv4": row.get("Asset IPV4", ""),
            "dns": row.get("DNS", ""),
            "solution": row.get("Solution", ""),
            "asset_tags": row.get("Asset Tags", row.get("Asset Tag", "")),
            "ignored": row.get("Ignored", False),
            "category": row.get("Category", ""),
            "cvss_rating": row.get("CVSS Rating", ""),
            "operating_system": row.get("Operating System", ""),
            "trurisk_score": row.get("TruRisk Score", ""),
            "results": row.get("Results", ""),
            # canonical fields used elsewhere
            "asset": row.get("Host", "")
        })
        
        # Update group metadata
        groups[group_key]["assets"].add(row.get("Host", ""))
        severity = row.get("Severity", "Moderate")
        if severity in groups[group_key]["severity_counts"]:
            groups[group_key]["severity_counts"][severity] += 1
        
        # Track earliest first detection and latest last detection
        if row.get("First Detected"):
            if not groups[group_key]["first_detected"] or row.get("First Detected") < groups[group_key]["first_detected"]:
                groups[group_key]["first_detected"] = row.get("First Detected")
        
        if row.get("Last Detected"):
            if not groups[group_key]["last_detected"] or row.get("Last Detected") > groups[group_key]["last_detected"]:
                groups[group_key]["last_detected"] = row.get("Last Detected")
        
        # Track operating systems
        if row.get("Operating System"):
            groups[group_key]["operating_systems"].add(row.get("Operating System"))

        # Track max TruRisk with fallback to CVSS Rating when missing
        try:
            tr_val = row.get("TruRisk Score", None)
            if pd.isna(tr_val) or tr_val in (None, "", 0, "0"):
                tr_val = row.get("CVSS Rating", 0)
            tr = float(parse_trurisk(tr_val))
            if tr > groups[group_key]["max_trurisk"]:
                groups[group_key]["max_trurisk"] = tr
        except Exception as e:
            try:
                logger.warning(f"[TRURISK-PARSE] failed for value='{tr_val}': {e}")
            except Exception:
                pass
    
    return groups


# determine_application_group, extract_application_name moved to grouping_helpers.py
# determine_group_severity, generate_poam_id, calculate_sla_due_date, determine_status, create_milestones moved to poam_builder.py


def build_poam_dataframe(groups: Dict[str, Dict], baseline: Optional[Dict[str, Dict]] = None) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Dict]]:
    """
    Build tidy grouped POA&M DataFrame with required columns and optional baseline merge.
    
    Args:
        groups: Dictionary of grouped vulnerabilities
        baseline: Optional baseline snapshot for comparison
        
    Returns:
        Tuple of (poam_df, change_log_df, snapshot_out)
    """
    try:
        rows = []
        change_rows: List[Dict[str, str]] = []
        current_year = datetime.now().year
        today = datetime.now().date()
        
        # Determine next sequential POAM ID index using baseline
        next_seq = determine_next_sequence(baseline)
        
        log_processing_stats("POA&M Building", total_groups=len(groups), baseline_items=len(baseline) if baseline else 0)
        
        for group_key, group_data in groups.items():
            base_item = baseline.get(group_key) if baseline else None
            
            # First check if this group will become a POA&M (without assigning ID yet)
            # Build POA&M row with temporary ID
            temp_poam_id = "TEMP-000-0000"
            row_dict = build_poam_row(
                group_key=group_key,
                group_data=group_data,
                poam_id=temp_poam_id,
                baseline_item=base_item,
                today=today,
                change_rows=change_rows
            )
            
            # Only assign real ID if row was created
            if row_dict:
                # Use baseline-preserved ID if exists; otherwise assign next sequential ID
                if base_item and base_item.get("poam_id"):
                    existing_id = str(base_item.get("poam_id"))
                    parts = existing_id.split('-')
                    if len(parts) == 3 and parts[0] == SYSTEM_CODE and parts[1].isdigit() and len(parts[1]) == 3 and parts[2].isdigit():
                        poam_id = existing_id
                    else:
                        poam_id = generate_poam_id(next_seq, current_year)
                        next_seq += 1
                else:
                    poam_id = generate_poam_id(next_seq, current_year)
                    next_seq += 1
                
                # Update the row with real ID
                row_dict["Finding Identifier"] = poam_id
                rows.append(row_dict)
                if POAM_DEBUG:
                    try:
                        logger.info(f"[TRURISK] group={group_key} max_trurisk={row_dict.get('TruRisk Score', 0)}")
                    except Exception:
                        pass
        
        # Detect closed groups (present in baseline but not in latest)
        # Add them to rows with Completed status so they remain visible
        if baseline:
            for b_key, b_item in baseline.items():
                if b_key not in groups:
                    # Add change log entry
                    change_rows.append({
                        "Timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        "POAM ID": b_item.get("poam_id", ""),
                        "Group Key": b_key,
                        "Change Type": "Closed",
                        "Field": "Finding Status",
                        "Old Value": b_item.get("finding_status", "Ongoing / In Process"),
                        "New Value": "Completed",
                    })
                    
                    # Add completed POA&M to rows so it stays in the grid
                    completed_row = {
                        "Finding Identifier": b_item.get("poam_id", ""),
                        "Control Family": "SI",  # Default
                        "Control ID": "SI-2",  # Default
                        "Vulnerability Name": b_key,  # Use group key as name
                        "Finding Description": "This finding is no longer detected in scans.",
                        "Risk Level": b_item.get("risk_level", "Moderate"),
                        "Finding Status": "Completed",  # Mark as completed
                        "POC": "",
                        "Initial Scheduled Completion Date": b_item.get("initial_scheduled_completion_date", ""),
                        "Updated Scheduled Completion Date": "",
                        "Comments": f"Completed: No longer detected in scan as of {today.strftime('%m/%d/%Y')}",
                        "Milestones": "1. Verified remediation complete",
                        "Resources Required": "",
                        "Notes": b_item.get("notes", ""),
                        "Group Key": b_key,
                        "TruRisk Score": 0,
                        "Affected Assets": 0,
                        "First Detected": "",
                        "Last Detected": "",
                    }
                    rows.append(completed_row)
        
        # Build DataFrames
        poam_df = pd.DataFrame(rows)
        change_log_df = pd.DataFrame(change_rows)
        
        # Build outgoing snapshot for next runs
        snapshot_out: Dict[str, Dict] = {}
        for _, r in poam_df.iterrows():
            snapshot_out[r["Group Key"]] = {
                "poam_id": r["Finding Identifier"],
                "group_key": r["Group Key"],
                "finding_status": r["Finding Status"],
                "risk_level": r["Risk Level"],
                "initial_scheduled_completion_date": r["Initial Scheduled Completion Date"],
                "notes": r.get("Notes", ""),
            }
        
        log_processing_stats("POA&M Built", total_poams=len(poam_df), changes=len(change_log_df))
        return poam_df, change_log_df, snapshot_out
        
    except Exception as e:
        handle_processing_error(e, "build_poam_dataframe", reraise=True)


def create_asset_detail_dataframe(groups: Dict[str, Dict], id_map: Dict[str, str]) -> pd.DataFrame:
    """Create simplified asset-level records for only those groups that became POA&Ms.
    Uses id_map (group_key -> POA&M ID) to ensure IDs match the main sheet.
    """
    asset_rows: List[Dict] = []
    
    for group_key, group_data in groups.items():
        # Only include groups that are in the POA&M output
        poam_id = id_map.get(group_key)
        if not poam_id:
            continue
        
        for vuln in group_data["vulnerabilities"]:
            row: Dict[str, object] = {
                "POAM ID": poam_id,
                "QID": vuln.get("qid", ""),
                "Title": vuln.get("title", ""),
                "Severity": vuln.get("severity", "Moderate"),
                "Asset Name": vuln.get("asset_name", ""),
                "Asset IPV4": vuln.get("asset_ipv4", ""),
                "First Detected": vuln.get("first_detected").strftime("%m/%d/%Y") if vuln.get("first_detected") else "",
                "Last Detected": vuln.get("last_detected").strftime("%m/%d/%Y") if vuln.get("last_detected") else "",
                "Status": vuln.get("status", ""),
                "Operating System": vuln.get("operating_system", ""),
                "Solution": vuln.get("solution", "")
            }
            asset_rows.append(row)

    return pd.DataFrame(asset_rows) if asset_rows else pd.DataFrame()


def _build_summary_data(poam_df: pd.DataFrame, change_log_df: Optional[pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Create (overview_df, by_os_df, by_poc_df, aging_df) summary tables from current POA&M and optional Change Log."""
    # Normalize statuses
    status_series = poam_df.get("Finding Status", pd.Series(dtype=str)).fillna("")
    def normalize_status(s: str) -> str:
        if not s:
            return "Ongoing / In Process"
        s = str(s)
        if s.startswith("Delayed") or s.startswith("Overdue"):
            return "Overdue - Needs Review"  # Consolidate all overdue statuses
        return s

    status_norm = status_series.apply(normalize_status)
    overview_counts = status_norm.value_counts().to_dict()

    # Add Created/Closed from change log if present
    created = 0
    closed = 0
    by_os_new = {}
    by_os_closed = {}
    if change_log_df is not None and not change_log_df.empty:
        created = (change_log_df["Change Type"] == "Created").sum()
        closed = (change_log_df["Change Type"] == "Closed").sum()
        # Tally by OS using Group Key prefix before first '_'
        def os_from_group(gk: str) -> str:
            if not isinstance(gk, str) or '_' not in gk:
                return "Other"
            return gk.split('_', 1)[0]
        for _, row in change_log_df.iterrows():
            gk = row.get("Group Key", "")
            os_key = os_from_group(gk)
            ct = row.get("Change Type", "")
            if ct == "Created":
                by_os_new[os_key] = by_os_new.get(os_key, 0) + 1
            elif ct == "Closed":
                by_os_closed[os_key] = by_os_closed.get(os_key, 0) + 1

    # Overview dataframe
    overview_rows = [
        {"Metric": "Total POA&Ms", "Count": int(len(poam_df))},
        {"Metric": "Ongoing / In Process", "Count": int(overview_counts.get("Ongoing / In Process", 0))},
        {"Metric": "Overdue - Needs Review", "Count": int(overview_counts.get("Overdue - Needs Review", 0))},
        {"Metric": "Risk Accepted", "Count": int(overview_counts.get("Risk Accepted", 0))},
        {"Metric": "False Positive", "Count": int(overview_counts.get("False Positive", 0))},
        {"Metric": "Created (new)", "Count": int(created)},
        {"Metric": "Closed", "Count": int(closed)},
    ]
    overview_df = pd.DataFrame(overview_rows)

    # By OS summary
    def os_key_from_row(val: str) -> str:
        # Use the Group Key if present for most reliable OS extraction
        return val.split('_', 1)[0] if isinstance(val, str) and '_' in val else "Other"

    # If Group Key present, use it; else derive from Operating System column coarse name
    if "Group Key" in poam_df.columns:
        os_keys = poam_df["Group Key"].apply(os_key_from_row)
    else:
        # Fallback: use first token of Operating System (e.g., "Windows 10" -> "Windows")
        os_keys = poam_df.get("Operating System", pd.Series(dtype=str)).apply(lambda s: str(s).split(' ', 1)[0] if isinstance(s, str) and s else "Other")

    poam_with_os = poam_df.copy()
    poam_with_os["__OS_KEY__"] = os_keys

    by_os_rows = []
    for os_name, subset in poam_with_os.groupby("__OS_KEY__"):
        st = subset["Finding Status"].fillna("").apply(normalize_status)
        row = {
            "OS": os_name,
            "Total": int(len(subset)),
            "Ongoing / In Process": int((st == "Ongoing / In Process").sum()),
            "Overdue - Needs Review": int((st == "Overdue - Needs Review").sum()),
            "Risk Accepted": int((st == "Risk Accepted").sum()),
            "False Positive": int((st == "False Positive").sum()),
            "Created (new)": int(by_os_new.get(os_name, 0)),
            "Closed": int(by_os_closed.get(os_name, 0)),
        }
        by_os_rows.append(row)
    by_os_df = pd.DataFrame(by_os_rows).sort_values(by=["OS"]).reset_index(drop=True)

    # By POC summary
    poc_series = poam_df.get("POC", pd.Series(dtype=str)).fillna("")
    by_poc_rows = []
    for poc_name, subset in poam_df.assign(__POC__=poc_series).groupby("POC"):
        # Exclude generic system admin bucket from summary
        if isinstance(poc_name, str) and poc_name.strip().lower() in {"system admin","system_admin","sysadmin","system administrator"}:
            continue
        st = subset["Finding Status"].fillna("").apply(normalize_status)
        row = {
            "POC": poc_name or "Unassigned",
            "Total": int(len(subset)),
            "Ongoing / In Process": int((st == "Ongoing / In Process").sum()),
            "Overdue - Needs Review": int((st == "Overdue - Needs Review").sum()),
            "Risk Accepted": int((st == "Risk Accepted").sum()),
            "False Positive": int((st == "False Positive").sum()),
        }
        by_poc_rows.append(row)
    by_poc_df = pd.DataFrame(by_poc_rows).sort_values(by=["POC"]).reset_index(drop=True)

    # SLA aging buckets based on days past SLA due date
    def days_past_sla(r: pd.Series) -> int:
        try:
            status = str(r.get("Finding Status", ""))
            if not r.get("Initial Scheduled Completion Date"):
                return 0
            due = pd.to_datetime(r.get("Initial Scheduled Completion Date"), errors="coerce").date()
            if not due:
                return 0
            delta = (datetime.now().date() - due).days
            return max(delta, 0)
        except Exception:
            return 0

    poam_df = poam_df.copy()
    poam_df["__DAYS_PAST_SLA__"] = poam_df.apply(days_past_sla, axis=1)
    buckets = [(0,30), (31,60), (61,90), (91,99999)]
    def bucket_name(d: int) -> str:
        for lo, hi in buckets:
            if lo <= d <= hi:
                return f"{lo}-{hi if hi<99999 else '90+'}"
        return "0-30"
    poam_df["__AGING_BUCKET__"] = poam_df["__DAYS_PAST_SLA__"].apply(bucket_name)
    aging_rows = []
    for bucket, subset in poam_df.groupby("__AGING_BUCKET__"):
        st = subset["Finding Status"].fillna("").apply(normalize_status)
        aging_rows.append({
            "Aging Bucket (days past SLA)": bucket,
            "Total": int(len(subset)),
            "Ongoing / In Process": int((st == "Ongoing / In Process").sum()),
            "Overdue - Needs Review": int((st == "Overdue - Needs Review").sum()),
            "Risk Accepted": int((st == "Risk Accepted").sum()),
        })
    aging_df = pd.DataFrame(aging_rows).sort_values(by=["Aging Bucket (days past SLA)"]).reset_index(drop=True)

    return overview_df, by_os_df, by_poc_df, aging_df


def write_excel_report(poam_df: pd.DataFrame, output_dir: Path, asset_df: pd.DataFrame | None = None, change_log_df: pd.DataFrame | None = None, always_include_change_log: bool = False) -> Path:
    """Write a POA&M Excel with 'POA&M', 'Summary', optional 'Asset Detail' and 'Change Log' sheets."""
    # Ensure output directory exists
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Deduplicate POA&M rows before export (keep first occurrence)
    if not poam_df.empty:
        # Deduplicate based on Finding Identifier to avoid duplicate POAMs
        if 'Finding Identifier' in poam_df.columns:
            poam_df = poam_df.drop_duplicates(subset=['Finding Identifier'], keep='first')
            logger.info(f"Deduplicated POA&M rows: {len(poam_df)} unique entries")
    
    # Generate timestamped filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = output_dir / f"POAM_{timestamp}.xlsx"
    
    # Ensure DataFrame is finalized before writing
    poam_df = poam_df.copy()

    wb = Workbook()
    ws = wb.active
    ws.title = "POA&M"

    # Write header and rows (restrict to official output columns)
    official_cols = [
        "Finding Identifier",
        "Control Family",
        "Control ID",
        "Vulnerability Name",
        "Finding Description",
        "Finding Source",
        "POC",
        "Resources Required",
        "Initial Scheduled Completion Date",
        "Milestones With Completion Dates",
        "Changes to Milestones with Completion Dates",
        "Updated Scheduled Completion Date",
        "Actual Completion Date",
        "Finding Status",
        "Risk Level",
        "Notes",
        "Mitigation",
        "Operating System",
        "Comments",
    ]
    display_cols = [c for c in official_cols if c in poam_df.columns]
    poam_display_df = poam_df[display_cols].copy()
    
    # CRITICAL FIX: Deduplicate display DataFrame to ensure POA&M sheet matches summary count
    # This handles cases where non-display columns (Group Key, Severity, etc.) differ
    if 'Finding Identifier' in poam_display_df.columns:
        original_count = len(poam_display_df)
        poam_display_df = poam_display_df.drop_duplicates(subset=['Finding Identifier'], keep='first')
        if len(poam_display_df) != original_count:
            logger.warning(f"Display DataFrame had duplicate Finding Identifiers: {original_count} -> {len(poam_display_df)} rows")

    headers = list(poam_display_df.columns)
    ws.append(headers)
    for _, row in poam_display_df.iterrows():
        # Convert NA/NaN values to empty strings for Excel compatibility
        excel_row = []
        for col in headers:
            val = row.get(col)
            if pd.isna(val) or val is None:
                excel_row.append("")
            else:
                # SECURITY: Sanitize to prevent Excel formula injection
                excel_row.append(sanitize_excel_value(val))
        ws.append(excel_row)

    # Freeze header, add filter
    ws.freeze_panes = ws['A2']
    ws.auto_filter.ref = ws.dimensions

    # Style header
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal='center')

    # Column widths
    for column in ws.columns:
        max_len = 0
        letter = column[0].column_letter
        for cell in column:
            try:
                max_len = max(max_len, len(str(cell.value)) if cell.value is not None else 0)
            except Exception:
                pass
        ws.column_dimensions[letter].width = min(max_len + 2, 50)

    # Enable wrap text for all cells for consistent presentation
    try:
        for row in ws.iter_rows(min_row=1, max_row=ws.max_row, min_col=1, max_col=ws.max_column):
            for cell in row:
                cell.alignment = Alignment(wrap_text=True, vertical='top', horizontal=(cell.alignment.horizontal if cell.alignment else 'left'))
    except Exception:
        pass

    # Apply severity fills to Risk Level column
    if "Risk Level" in headers:
        risk_idx = headers.index("Risk Level") + 1
        for r in range(2, ws.max_row + 1):
            risk = ws.cell(row=r, column=risk_idx).value
            if risk in SEVERITY_COLORS:
                col = SEVERITY_COLORS[risk]
                ws.cell(row=r, column=risk_idx).fill = PatternFill(start_color=col, end_color=col, fill_type="solid")

    # Summary sheet (always include)
    try:
        overview_df, by_os_df, by_poc_df, aging_df = _build_summary_data(poam_df, change_log_df)
        ws_sum = wb.create_sheet("Summary")
        # Overview block
        ws_sum.append(["Metric", "Count"])
        for _, r in overview_df.iterrows():
            ws_sum.append([r["Metric"], r["Count"]])
        ws_sum.append([])
        # By OS block
        ws_sum.append(["OS", "Total", "Ongoing / In Process", "Overdue - Needs Review", "Risk Accepted", "False Positive", "Created (new)", "Closed"])
        for _, r in by_os_df.iterrows():
            ws_sum.append([
                r.get("OS",""), r.get("Total",0), r.get("Ongoing / In Process",0), r.get("Overdue - Needs Review",0),
                r.get("Risk Accepted",0), r.get("False Positive",0), r.get("Created (new)",0), r.get("Closed",0)
            ])
        ws_sum.append([])
        # By POC block
        ws_sum.append(["POC", "Total", "Ongoing / In Process", "Overdue - Needs Review", "Risk Accepted", "False Positive"])
        for _, r in by_poc_df.iterrows():
            ws_sum.append([
                r.get("POC",""), r.get("Total",0), r.get("Ongoing / In Process",0), r.get("Overdue - Needs Review",0),
                r.get("Risk Accepted",0), r.get("False Positive",0)
            ])
        ws_sum.append([])
        # Aging block
        ws_sum.append(["Aging Bucket (days past SLA)", "Total", "Ongoing / In Process", "Overdue - Needs Review", "Risk Accepted"])
        for _, r in aging_df.iterrows():
            ws_sum.append([
                r.get("Aging Bucket (days past SLA)",""), r.get("Total",0), r.get("Ongoing / In Process",0),
                r.get("Overdue - Needs Review",0), r.get("Risk Accepted",0)
            ])
        # Style summary header rows
        # Bold top-level section headers (first row of each section)
        header_rows = [1, overview_df.shape[0] + 3, overview_df.shape[0] + 3 + by_os_df.shape[0] + 2, overview_df.shape[0] + 3 + by_os_df.shape[0] + 2 + by_poc_df.shape[0] + 2]
        for row_idx in header_rows:
            for cell in ws_sum[row_idx]:
                cell.font = Font(bold=True)
        ws_sum.auto_filter.ref = ws_sum.dimensions
        # Wrap text in Summary for consistent presentation
        try:
            for row in ws_sum.iter_rows(min_row=1, max_row=ws_sum.max_row, min_col=1, max_col=ws_sum.max_column):
                for cell in row:
                    cell.alignment = Alignment(wrap_text=True, vertical='top', horizontal=(cell.alignment.horizontal if cell.alignment else 'left'))
        except Exception:
            pass
        # Move Summary to be the first sheet
        wb._sheets.remove(ws_sum)
        wb._sheets.insert(0, ws_sum)
    except Exception as e:
        logger.warning(f"Failed to build Summary sheet: {e}")

    # Optional: Asset Detail sheet
    if asset_df is not None and not asset_df.empty:
        # Deduplicate asset detail rows (QID, Asset IPV4, Severity)
        dedup_cols = []
        if 'QID' in asset_df.columns:
            dedup_cols.append('QID')
        if 'Asset IPV4' in asset_df.columns:
            dedup_cols.append('Asset IPV4')
        if 'Severity' in asset_df.columns:
            dedup_cols.append('Severity')
        
        if dedup_cols:
            asset_df = asset_df.drop_duplicates(subset=dedup_cols, keep='first')
            logger.info(f"Deduplicated Asset Detail rows: {len(asset_df)} unique entries")
        
        ws2 = wb.create_sheet("Asset Detail")
        headers2 = list(asset_df.columns)
        ws2.append(headers2)
        
        # Write data rows with explicit data type protection
        for row_idx, row in enumerate(asset_df.iterrows(), start=2):
            _, row_data = row
            for col_idx, col in enumerate(headers2, start=1):
                val = row_data.get(col)
                cell = ws2.cell(row=row_idx, column=col_idx)
                
                if pd.isna(val) or val is None:
                    cell.value = ""
                else:
                    # SECURITY: Sanitize to prevent Excel formula injection
                    sanitized_val = sanitize_excel_value(val)
                    cell.value = sanitized_val
                    # Force as string to prevent Excel auto-interpretation
                    cell.data_type = 's'  # 's' = string type

        ws2.freeze_panes = ws2['A2']
        ws2.auto_filter.ref = ws2.dimensions
        for cell in ws2[1]:
            cell.font = Font(bold=True)
            cell.alignment = Alignment(horizontal='center')
        for column in ws2.columns:
            max_len = 0
            letter = column[0].column_letter
            for cell in column:
                try:
                    max_len = max(max_len, len(str(cell.value)) if cell.value is not None else 0)
                except Exception:
                    pass
            ws2.column_dimensions[letter].width = min(max_len + 2, 50)
        # Wrap text in Asset Detail for consistent presentation
        try:
            for row in ws2.iter_rows(min_row=1, max_row=ws2.max_row, min_col=1, max_col=ws2.max_column):
                for cell in row:
                    cell.alignment = Alignment(wrap_text=True, vertical='top', horizontal=(cell.alignment.horizontal if cell.alignment else 'left'))
        except Exception:
            pass

    # Optional: Change Log sheet
    if change_log_df is not None and (always_include_change_log or not change_log_df.empty):
        ws3 = wb.create_sheet("Change Log")
        if change_log_df.empty:
            # Still add headers for clarity
            headers3 = ["Timestamp","POAM ID","Group Key","Change Type","Field","Old Value","New Value"]
            ws3.append(headers3)
            ws3.append([datetime.now().strftime('%Y-%m-%d %H:%M:%S'), "", "", "No Changes", "", "", ""])
        else:
            headers3 = list(change_log_df.columns)
            ws3.append(headers3)
            for _, row in change_log_df.iterrows():
                excel_row3 = []
                for col in headers3:
                    val = row.get(col)
                    excel_row3.append("" if (pd.isna(val) or val is None) else val)
                ws3.append(excel_row3)
        ws3.freeze_panes = ws3['A2']
        ws3.auto_filter.ref = ws3.dimensions
        for cell in ws3[1]:
            cell.font = Font(bold=True)
            cell.alignment = Alignment(horizontal='center')
        for column in ws3.columns:
            max_len = 0
            letter = column[0].column_letter
            for cell in column:
                try:
                    max_len = max(max_len, len(str(cell.value)) if cell.value is not None else 0)
                except Exception:
                    pass
            ws3.column_dimensions[letter].width = min(max_len + 2, 50)

    # Safe save with error handling
    try:
        wb.save(output_file)
        logger.info(f"Excel report saved: {output_file}")
        
        # Verify file was created
        if not output_file.exists():
            raise IOError(f"File was not created: {output_file}")
        
        # Verify file is not empty
        if output_file.stat().st_size == 0:
            raise IOError(f"File is empty: {output_file}")
        
        logger.info(f"Excel report verified: {output_file.stat().st_size} bytes")
        return output_file
        
    except Exception as e:
        logger.error(f"Failed to save Excel report: {e}")
        # Try alternative filename if there's a conflict
        try:
            alt_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            alt_output = output_dir / f"POAM_{alt_timestamp}.xlsx"
            wb.save(alt_output)
            logger.info(f"Excel report saved to alternative path: {alt_output}")
            return alt_output
        except Exception as e2:
            logger.error(f"Failed to save to alternative path: {e2}")
            raise IOError(f"Could not save Excel report: {e}") from e


def process_csv_to_poam_canonical(
    csv_path: Path, 
    output_dir: Path, 
    baseline_mode: str = "latest", 
    baseline_file: Optional[Path] = None, 
    save_snapshot_after: bool = True,
    use_canonical_keys: bool = True
) -> Path:
    """
    NEW: Main processing function using canonical key system.
    
    Args:
        csv_path: Path to vulnerability scan CSV file
        output_dir: Directory for output files
        baseline_mode: Baseline comparison mode ('latest', 'file', or 'none')
        baseline_file: Specific baseline file to use (if baseline_mode='file')
        save_snapshot_after: Whether to save snapshot after processing
        use_canonical_keys: Use canonical key grouping (recommended)
        
    Returns:
        Path to generated Excel report
    """
    global QA_REPORT
    QA_REPORT = []  # Reset QA report for this run
    
    try:
        logger.info(f"[1/9] Processing CSV file: {csv_path}")
        logger.info(f"Using canonical key system: {use_canonical_keys}")
        
        # Validate CSV file
        is_valid, error_msg = validate_csv_file(csv_path)
        if not is_valid:
            raise ValidationError(f"CSV validation failed: {error_msg}")
        
        # Validate output directory
        is_valid, error_msg = validate_output_directory(output_dir)
        if not is_valid:
            raise ValidationError(f"Output directory validation failed: {error_msg}")
        
        # Read CSV with schema mapping
        raw_df, src_map = read_csv(csv_path)
        logger.info(f"[2/9] Loaded raw records: {len(raw_df)}")
        
        # Get column map from src_map
        column_map = src_map.get('_column_map', {})
        if not column_map:
            raise ValidationError("Schema mapping failed - no column map available")
        
        # Group using canonical keys
        logger.info(f"[3/9] Grouping vulnerabilities by canonical key")
        groups = group_by_canonical_key(raw_df, column_map)
        logger.info(f"[4/9] Grouped into {len(groups)} canonical keys")
        
        # Load baseline
        baseline: Dict[str, Dict] = {}
        if baseline_mode == "latest":
            logger.info("[5/9] Loading latest baseline")
            baseline = load_latest_snapshot()
            if baseline:
                logger.info(f"Loaded baseline with {len(baseline)} groups")
            else:
                logger.info("No baseline found; all vulnerabilities will be NEW")
        elif baseline_mode == "file" and baseline_file:
            logger.info(f"[5/9] Loading baseline from file: {baseline_file}")
            suffix = baseline_file.suffix.lower()
            if suffix == '.json':
                baseline = load_snapshot_file(baseline_file)
            elif suffix in {'.xlsx', '.xlsm'}:
                baseline = load_snapshot_from_workbook(baseline_file)
            if baseline:
                logger.info(f"Loaded baseline with {len(baseline)} groups")
        
        # Generate QA outputs
        logger.info("[6/9] Generating QA outputs")
        qa_outputs = generate_all_qa_outputs(groups, baseline, QA_REPORT, output_dir)
        logger.info(f"Generated QA outputs: {list(qa_outputs.keys())}")
        
        # Check for BLOCKER issues
        blocker_count = sum(1 for entry in QA_REPORT if entry.get('severity') == 'BLOCKER')
        if blocker_count > 0:
            logger.error(f"⚠️  {blocker_count} BLOCKER issue(s) found!")
            logger.error("Review qa_report.csv before proceeding")
            logger.error("Processing will continue but baseline will NOT be saved")
            save_snapshot_after = False
        
        # Build POA&M DataFrame (using canonical keys)
        logger.info("[7/9] Building POA&M dataframe")
        # TODO: Create build_poam_dataframe_canonical() or update existing
        # For now, convert groups to old format for compatibility
        poam_df, change_log_df, snapshot_out = build_poam_dataframe(groups, baseline=baseline if baseline else None)
        logger.info(f"Built POA&M with {len(poam_df)} rows")
        
        # Generate Excel report
        logger.info("[8/9] Generating Excel report")
        
        # Create Excel with POA&M sheet (returns actual path with timestamp)
        report_path = write_excel_report(poam_df, output_dir, change_log_df=change_log_df)
        logger.info(f"Excel report saved: {report_path}")
        
        # Generate summary JSON for web interface
        try:
            import json
            poam_list = []
            
            # Build lookup from groups for asset details (groups has full data)
            asset_lookup = {}
            for group_key, group_data in groups.items():
                asset_lookup[group_key] = group_data.get("assets", [])
            
            for _, row in poam_df.iterrows():
                finding_id = str(row.get("Finding Identifier", "N/A"))
                group_key = str(row.get("Group Key", ""))
                
                # Get asset count from DataFrame
                asset_count = int(row.get("Unique Assets", 0))
                
                # Get asset details from groups
                asset_details = []
                if group_key in asset_lookup:
                    for asset in asset_lookup[group_key]:
                        # Handle both dict and string formats
                        if isinstance(asset, dict):
                            asset_details.append({
                                "asset_name": str(asset.get("asset_name", "")),
                                "asset_ip": str(asset.get("asset_ip", "")),
                                "os": str(asset.get("operating_system", asset.get("os", "")))
                            })
                        elif isinstance(asset, str):
                            # Asset is just an ID string
                            asset_details.append({
                                "asset_name": asset,
                                "asset_ip": "",
                                "os": ""
                            })
                
                poam_list.append({
                    "finding_id": finding_id,
                    "vulnerability_name": str(row.get("Vulnerability Name", "Unknown")),
                    "risk_level": str(row.get("Risk Level", "Moderate")),
                    "status": str(row.get("Finding Status", "Ongoing / In Process")),
                    "affected_assets": asset_count,
                    "scheduled_completion": str(row.get("Initial Scheduled Completion Date", "N/A")),
                    "poc": str(row.get("POC", "")),
                    "control_family": str(row.get("Control Family", "SI")),
                    "control_id": str(row.get("Control ID", "SI-2")),
                    "operating_system": str(row.get("Operating System", "")),
                    "mitigation": str(row.get("Mitigation", "")),
                    "finding_description": str(row.get("Finding Description", "")),
                    "assets": asset_details
                })
            
            summary = {
                "generated_at": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                "total_poams": len(poam_list),
                "overview": [],
                "by_os": [],
                "by_poc": [],
                "aging": [],
                "changes": (change_log_df.to_dict(orient='records') if change_log_df is not None and not change_log_df.empty else []),
                "poams": poam_list
            }
            
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            json_path = output_dir / f"summary_{timestamp}.json"
            
            # Ensure output directory exists
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # Write summary JSON
            json_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
            logger.info(f" Summary JSON saved: {json_path} ({len(poam_list)} POA&Ms)")
            
            # Verify file was created
            if not json_path.exists():
                raise FileNotFoundError(f"Summary JSON was not created at {json_path}")
                
        except Exception as e:
            logger.error(f" CRITICAL: Failed to generate summary JSON: {e}")
            import traceback
            logger.error(traceback.format_exc())
            raise  # Re-raise to fail the job instead of silently continuing
        
        # Save snapshot if no blockers
        if save_snapshot_after and not blocker_count:
            logger.info("[9/9] Saving baseline snapshot")
            snapshot_path = save_snapshot(snapshot_out)
            if snapshot_path:
                logger.info(f"Baseline snapshot saved: {snapshot_path}")
        else:
            if blocker_count:
                logger.warning("[9/9] Skipping baseline save due to BLOCKER issues")
            else:
                logger.info("[9/9] Baseline save skipped (save_snapshot_after=False)")
        
        logger.info("✅ Processing complete!")
        logger.info(f"📊 Report: {report_path}")
        logger.info(f"📋 QA outputs: {output_dir}")
        
        return report_path
        
    except Exception as e:
        logger.error(f"Processing failed: {e}")
        import traceback
        logger.error(traceback.format_exc())
        raise


def process_csv_to_poam(csv_path: Path, output_dir: Path, baseline_mode: str = "latest", baseline_file: Optional[Path] = None, save_snapshot_after: bool = True) -> Path:
    """
    Main processing function that converts CSV to POA&M Excel report, with optional baseline comparison.
    
    Args:
        csv_path: Path to Qualys CSV file
        output_dir: Directory for output files
        baseline_mode: Baseline comparison mode ('latest', 'file', or 'none')
        baseline_file: Specific baseline file to use (if baseline_mode='file')
        save_snapshot_after: Whether to save snapshot after processing
        
    Returns:
        Path to generated Excel report
        
    Raises:
        ValidationError: If input validation fails
        FileNotFoundError: If required files not found
        Exception: For other processing errors
    """
    try:
        logger.info(f"[1/8] Processing CSV file: {csv_path}")
        
        # Validate CSV file
        is_valid, error_msg = validate_csv_file(csv_path)
        if not is_valid:
            raise ValidationError(f"CSV validation failed: {error_msg}")
        
        # Validate output directory
        is_valid, error_msg = validate_output_directory(output_dir)
        if not is_valid:
            raise ValidationError(f"Output directory validation failed: {error_msg}")
        
        # Read CSV using original behavior
        raw_df, src_map = read_csv(csv_path)
        logger.info(f"[2/8] Loaded raw records: {len(raw_df)}")

        # Normalize to our schema
        df = normalize_dataframe(raw_df, src_map)
        logger.info(f"[3/8] Normalized columns -> {len(df.columns)} columns")
        logger.info(f"[3.5/8] Normalized rows -> {len(df)} rows")
        
        # Validate we have data
        if df.empty:
            logger.error("Normalized DataFrame is empty!")
            logger.error(f"Raw DataFrame had {len(raw_df)} rows")
            logger.error(f"Raw columns: {list(raw_df.columns)}")
            logger.error(f"Column mapping used: {src_map}")
            raise ValidationError(
                f"Normalized DataFrame is empty. Raw CSV had {len(raw_df)} rows with columns: {list(raw_df.columns)[:10]}. "
                f"This usually means the CSV format doesn't match Qualys export format. "
                f"Expected columns like: QID, Title, Severity, IP, etc."
            )
        
        validate_dataframe_not_empty(df, "Normalized DataFrame")
        
        # Keep ignored findings for compliance - they will be marked as "Risk Accepted"
        if "Ignored" in df.columns:
            ignored_count = df["Ignored"].fillna(False).sum()
            logger.info(f"Found {ignored_count} ignored findings - will be marked as 'Risk Accepted' for compliance")

        # Group vulnerabilities by OS and Title pattern
        groups = group_vulnerabilities_by_os_and_title_pattern(df)
        logger.info(f"[4/8] Grouped into {len(groups)} POA&M groups")
        
        # Load baseline if requested
        baseline: Dict[str, Dict] = {}
        if baseline_mode == "latest":
            logger.info("[5/8] Baseline mode: latest")
            baseline = load_latest_snapshot()
            if baseline:
                logger.info(f"Loaded latest baseline with {len(baseline)} groups")
            else:
                logger.info("No baseline found; proceeding without baseline")
        elif baseline_mode == "file" and baseline_file:
            logger.info(f"[5/8] Baseline mode: file -> {baseline_file}")
            # Accept JSON or XLSX baselines
            suffix = baseline_file.suffix.lower()
            if suffix == '.json':
                baseline = load_snapshot_file(baseline_file)
            elif suffix in {'.xlsx', '.xlsm'}:
                baseline = load_snapshot_from_workbook(baseline_file)
            else:
                baseline = load_snapshot_file(baseline_file)
            if baseline:
                logger.info(f"Loaded baseline file {baseline_file} with {len(baseline)} groups")
            else:
                logger.info("Baseline file produced no records; proceeding without baseline")

        # Build POA&M DataFrame and change log
        logger.info("[6/8] Building POA&M dataframe and Change Log")
        poam_df, change_log_df, snapshot_out = build_poam_dataframe(groups, baseline=baseline if baseline else None)
        logger.info(f"Built POA&M with {len(poam_df)} rows; Change Log entries: {0 if change_log_df is None else len(change_log_df)}")
        
        # Build asset-level detail using the same POA&M IDs as main sheet
        try:
            id_map = {str(r.get("Group Key")): str(r.get("Finding Identifier")) for _, r in poam_df.iterrows() if r.get("Group Key") and r.get("Finding Identifier")}
        except Exception as e:
            logger.warning(f"Error building ID map: {e}")
            id_map = {}
        asset_df = create_asset_detail_dataframe(groups, id_map)

        # Write Excel report with Summary sheet and Change Log (include if baseline mode not 'none')
        logger.info("[7/8] Writing Excel report")
        output_file = write_excel_report(
            poam_df,
            output_dir,
            asset_df=asset_df,
            change_log_df=change_log_df if change_log_df is not None else pd.DataFrame(),
            always_include_change_log=(baseline_mode != "none")
        )

        # Export machine-readable summary JSON for integrations (SharePoint/Jira/email)
        try:
            summary_overview, summary_by_os, summary_by_poc, summary_aging = _build_summary_data(poam_df, change_log_df)
            
            # Add POA&M list for web interface display with asset details
            poam_list = []
            for _, row in poam_df.iterrows():
                # Try multiple column names for asset count
                asset_count = 0
                for col in ["Unique Assets", "Affected Assets", "Asset Count"]:
                    if col in row and pd.notna(row.get(col)):
                        asset_count = int(row.get(col, 0))
                        break
                
                finding_id = str(row.get("Finding Identifier", "N/A"))
                
                # Get asset details for this POA&M from asset_df
                assets_for_poam = []
                if asset_df is not None and len(asset_df) > 0:
                    matching_assets = asset_df[asset_df['POAM ID'] == finding_id]
                    for _, asset_row in matching_assets.iterrows():
                        assets_for_poam.append({
                            "asset_name": str(asset_row.get("Asset Name", "")),
                            "asset_ip": str(asset_row.get("Asset IPV4", "")),
                            "qid": str(asset_row.get("QID", "")),
                            "title": str(asset_row.get("Title", "")),
                            "severity": str(asset_row.get("Severity", "")),
                            "first_detected": str(asset_row.get("First Detected", "")),
                            "last_detected": str(asset_row.get("Last Detected", ""))
                        })
                
                poam_list.append({
                    "finding_id": finding_id,
                    "vulnerability_name": str(row.get("Vulnerability Name", "Unknown")),
                    "risk_level": str(row.get("Risk Level", "Moderate")),
                    "status": str(row.get("Finding Status", "Ongoing / In Process")),
                    "affected_assets": asset_count,
                    "scheduled_completion": str(row.get("Initial Scheduled Completion Date", "N/A")),
                    "due_date": str(row.get("Initial Scheduled Completion Date", "N/A")),
                    "poc": str(row.get("POC", "")),
                    "control_family": str(row.get("Control Family", "SI")),
                    "control_id": str(row.get("Control ID", "SI-2")),
                    "operating_system": str(row.get("Operating System", "")),
                    "finding_description": str(row.get("Finding Description", "")),
                    "milestones": str(row.get("Milestones With Completion Dates", "")),
                    "mitigation": str(row.get("Milestones With Completion Dates", row.get("Mitigation", ""))),
                    "assets": assets_for_poam  # Detailed asset list
                })
            
            summary = {
                "generated_at": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                "overview": summary_overview.to_dict(orient='records'),
                "by_os": summary_by_os.to_dict(orient='records'),
                "by_poc": summary_by_poc.to_dict(orient='records'),
                "aging": summary_aging.to_dict(orient='records'),
                "changes": (change_log_df.to_dict(orient='records') if change_log_df is not None else []),
                "poams": poam_list  # Add POA&M list for web interface
            }
            outdir = Path(output_dir)
            outdir.mkdir(parents=True, exist_ok=True)
            json_path = outdir / f"summary_{datetime.now().strftime('%Y-%m-%d_%H%M%S')}.json"
            json_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
            logger.info(f"Summary JSON exported: {json_path}")
        except Exception as e:
            logger.warning(f"Failed to export summary JSON: {e}")
        
        # Save snapshot for next comparison
        if save_snapshot_after:
            logger.info("[8/8] Saving baseline snapshot for next run")
            save_snapshot(snapshot_out)

        logger.info(f"Processing complete. Report saved to: {output_file}")
        return output_file
        
    except ValidationError as e:
        logger.error(f"Validation error: {e}")
        raise
    except Exception as e:
        handle_processing_error(e, "process_csv_to_poam", reraise=True)


def run_cli_mode(csv_file: str, output_dir: str, baseline: Optional[str] = None, baseline_file: Optional[str] = None):
    """
    CLI mode entry point.
    """
    try:
        csv_path = Path(csv_file)
        if not csv_path.exists():
            raise FileNotFoundError(f"CSV file not found: {csv_path}")
        
        output_path = Path(output_dir)
        # Determine baseline mode
        baseline_mode = "none"
        baseline_path: Optional[Path] = None
        if baseline_file:
            baseline_mode = "file"
            baseline_path = Path(baseline_file)
        elif (baseline or "").lower() == "latest":
            baseline_mode = "latest"

        result_file = process_csv_to_poam(csv_path, output_path, baseline_mode=baseline_mode, baseline_file=baseline_path)
        
        print(f"✅ POA&M report generated successfully!")
        print(f"📄 Report saved to: {result_file}")
        
    except Exception as e:
        logger.error(f"CLI processing failed: {e}")
        print(f"❌ Error: {e}")
        raise

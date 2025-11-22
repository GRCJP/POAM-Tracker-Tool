"""
Security utilities for POA&M Tool
Implements security controls for OWASP Top 10 compliance
"""

import re
import logging
from pathlib import Path
from typing import Tuple, Any
import hashlib

logger = logging.getLogger(__name__)

# Security constants
MAX_CSV_SIZE = 100 * 1024 * 1024  # 100MB
MAX_ATTACHMENT_SIZE = 50 * 1024 * 1024  # 50MB
MAX_ROWS = 1_000_000
ALLOWED_ATTACHMENT_EXTS = {".pdf", ".png", ".jpg", ".jpeg", ".eml", ".msg"}
BLOCKED_EXTS = {".exe", ".bat", ".cmd", ".ps1", ".vbs", ".js", ".dll", ".msi", ".sh", ".scr", ".com"}


def sanitize_poam_id(poam_id: str) -> str:
    """
    Sanitize POA&M ID to prevent path traversal attacks.
    
    Removes path separators, parent directory references, and limits length.
    
    Args:
        poam_id: Raw POA&M identifier
        
    Returns:
        Sanitized POA&M ID safe for use in file paths
        
    Example:
        >>> sanitize_poam_id("FECCI-001-2024")
        'FECCI-001-2024'
        >>> sanitize_poam_id("../../etc/passwd")
        '______etc_passwd'
    """
    if not poam_id:
        return "UNKNOWN"
    
    # Remove path separators and parent directory references
    # Replace /, \, and . with underscore
    safe_id = re.sub(r'[/\\\.]+', '_', str(poam_id))
    
    # Remove any remaining special characters except alphanumeric, dash, underscore
    safe_id = re.sub(r'[^a-zA-Z0-9\-_]', '_', safe_id)
    
    # Limit length to prevent filesystem issues
    safe_id = safe_id[:100]
    
    # Ensure it's not empty after sanitization
    if not safe_id or safe_id.strip('_') == '':
        return "UNKNOWN"
    
    return safe_id


def sanitize_excel_value(value: Any) -> Any:
    """
    Prevent Excel formula injection attacks.
    
    Excel formulas starting with =, +, -, @ can execute code when opened.
    This function prefixes such values with a single quote to treat them as text.
    
    Args:
        value: Cell value to sanitize
        
    Returns:
        Sanitized value safe for Excel export
        
    Example:
        >>> sanitize_excel_value("=1+1")
        "'=1+1"
        >>> sanitize_excel_value("Normal text")
        'Normal text'
    """
    if value is None:
        return value
    
    # Convert to string for checking
    str_value = str(value)
    
    # Check if value starts with formula indicators
    if str_value and len(str_value) > 0 and str_value[0] in ('=', '+', '-', '@'):
        # Prefix with single quote to force text interpretation
        return "'" + str_value
    
    return value


def validate_attachment_file(filepath: Path) -> Tuple[bool, str]:
    """
    Validate attachment file for security compliance.
    
    Checks:
    - File extension is in allowed list
    - No double extensions (e.g., file.pdf.exe)
    - File size is within limits
    - File exists and is readable
    
    Args:
        filepath: Path to attachment file
        
    Returns:
        Tuple of (is_valid, error_message)
        
    Example:
        >>> validate_attachment_file(Path("report.pdf"))
        (True, "")
        >>> validate_attachment_file(Path("malware.exe"))
        (False, "File type not allowed: .exe")
    """
    try:
        # Check file exists
        if not filepath.exists():
            return False, f"File not found: {filepath.name}"
        
        if not filepath.is_file():
            return False, f"Not a file: {filepath.name}"
        
        # Check extension (case-insensitive)
        ext = filepath.suffix.lower()
        
        # Check against blocked list first (security priority)
        if ext in BLOCKED_EXTS:
            logger.warning(f"SECURITY: Blocked file type attempted: {ext} - {filepath.name}")
            return False, f"Blocked file type for security: {ext}"
        
        # Check against allowed list
        if ext not in ALLOWED_ATTACHMENT_EXTS:
            return False, f"File type not allowed: {ext}"
        
        # Check for double extensions (e.g., file.pdf.exe)
        suffixes = filepath.suffixes
        if len(suffixes) > 1:
            logger.warning(f"SECURITY: Multiple extensions detected: {suffixes} - {filepath.name}")
            return False, "Multiple file extensions not allowed for security"
        
        # Check file size
        file_size = filepath.stat().st_size
        if file_size > MAX_ATTACHMENT_SIZE:
            size_mb = file_size / (1024 * 1024)
            max_mb = MAX_ATTACHMENT_SIZE / (1024 * 1024)
            return False, f"File too large: {size_mb:.1f}MB (max {max_mb:.0f}MB)"
        
        # Check for zero-byte files
        if file_size == 0:
            return False, "File is empty (0 bytes)"
        
        return True, ""
        
    except Exception as e:
        logger.error(f"Error validating attachment file {filepath}: {e}")
        return False, f"Validation error: {e}"


def validate_csv_size(csv_path: Path) -> Tuple[bool, str]:
    """
    Validate CSV file size to prevent DoS attacks.
    
    Args:
        csv_path: Path to CSV file
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    try:
        if not csv_path.exists():
            return False, f"File not found: {csv_path}"
        
        file_size = csv_path.stat().st_size
        
        if file_size > MAX_CSV_SIZE:
            size_mb = file_size / (1024 * 1024)
            max_mb = MAX_CSV_SIZE / (1024 * 1024)
            return False, f"CSV file too large: {size_mb:.1f}MB (max {max_mb:.0f}MB)"
        
        if file_size == 0:
            return False, "CSV file is empty"
        
        return True, ""
        
    except Exception as e:
        logger.error(f"Error validating CSV size {csv_path}: {e}")
        return False, f"Validation error: {e}"


def calculate_file_hash(filepath: Path, algorithm: str = 'sha256') -> str:
    """
    Calculate cryptographic hash of a file for integrity verification.
    
    Args:
        filepath: Path to file
        algorithm: Hash algorithm (sha256, sha1, md5)
        
    Returns:
        Hex digest of file hash
        
    Example:
        >>> calculate_file_hash(Path("data.csv"))
        'a3b2c1d4e5f6...'
    """
    try:
        if algorithm == 'sha256':
            hasher = hashlib.sha256()
        elif algorithm == 'sha1':
            hasher = hashlib.sha1()
        elif algorithm == 'md5':
            hasher = hashlib.md5()
        else:
            raise ValueError(f"Unsupported hash algorithm: {algorithm}")
        
        with open(filepath, 'rb') as f:
            # Read in chunks to handle large files
            for chunk in iter(lambda: f.read(4096), b''):
                hasher.update(chunk)
        
        return hasher.hexdigest()
        
    except Exception as e:
        logger.error(f"Error calculating hash for {filepath}: {e}")
        return ""


def validate_csv_integrity(csv_path: Path, expected_hash: str = None, algorithm: str = 'sha256') -> Tuple[bool, str]:
    """
    Validate CSV file integrity using cryptographic hash.
    
    Args:
        csv_path: Path to CSV file
        expected_hash: Expected hash value (optional)
        algorithm: Hash algorithm to use
        
    Returns:
        Tuple of (is_valid, hash_or_error_message)
    """
    try:
        actual_hash = calculate_file_hash(csv_path, algorithm)
        
        if not actual_hash:
            return False, "Failed to calculate file hash"
        
        if expected_hash:
            if actual_hash.lower() == expected_hash.lower():
                return True, actual_hash
            else:
                logger.warning(f"SECURITY: Hash mismatch for {csv_path.name}")
                return False, f"Hash mismatch (expected: {expected_hash[:16]}..., got: {actual_hash[:16]}...)"
        
        # No expected hash provided, just return calculated hash
        return True, actual_hash
        
    except Exception as e:
        logger.error(f"Error validating CSV integrity {csv_path}: {e}")
        return False, f"Integrity check error: {e}"


def validate_snapshot_schema(snapshot: dict) -> Tuple[bool, str]:
    """
    Validate baseline snapshot has expected structure.
    
    Prevents loading of tampered or malformed snapshot files.
    
    Args:
        snapshot: Snapshot dictionary to validate
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    try:
        if not isinstance(snapshot, dict):
            return False, "Snapshot must be a dictionary"
        
        if not snapshot:
            # Empty snapshot is valid
            return True, ""
        
        required_keys = {'poam_id', 'group_key', 'finding_status', 'risk_level'}
        
        for group_key, data in snapshot.items():
            if not isinstance(data, dict):
                return False, f"Invalid data for group '{group_key}': must be a dictionary"
            
            missing_keys = required_keys - set(data.keys())
            if missing_keys:
                return False, f"Missing required keys in group '{group_key}': {missing_keys}"
            
            # Validate data types
            if not isinstance(data.get('poam_id'), str):
                return False, f"Invalid poam_id type in group '{group_key}'"
            
            if not isinstance(data.get('group_key'), str):
                return False, f"Invalid group_key type in group '{group_key}'"
        
        return True, ""
        
    except Exception as e:
        logger.error(f"Error validating snapshot schema: {e}")
        return False, f"Schema validation error: {e}"


def log_security_event(event_type: str, details: dict, level: str = "WARNING"):
    """
    Log security-relevant events for audit trail.
    
    Args:
        event_type: Type of security event (e.g., FILE_ACCESS, VALIDATION_FAILED)
        details: Dictionary of event details
        level: Log level (INFO, WARNING, ERROR)
    """
    try:
        details_str = ", ".join([f"{k}={v}" for k, v in details.items()])
        log_msg = f"SECURITY_EVENT: {event_type} - {details_str}"
        
        if level.upper() == "ERROR":
            logger.error(log_msg)
        elif level.upper() == "WARNING":
            logger.warning(log_msg)
        else:
            logger.info(log_msg)
            
    except Exception as e:
        logger.error(f"Error logging security event: {e}")


def sanitize_filename(filename: str) -> str:
    """
    Sanitize filename to prevent path traversal and special character issues.
    
    Args:
        filename: Original filename
        
    Returns:
        Sanitized filename safe for filesystem operations
    """
    if not filename:
        return "unnamed_file"
    
    # Get just the filename without path
    filename = Path(filename).name
    
    # Remove or replace unsafe characters
    # Keep alphanumeric, dash, underscore, and single dot for extension
    safe_name = re.sub(r'[^\w\-\.]', '_', filename)
    
    # Prevent multiple dots (except for extension)
    parts = safe_name.rsplit('.', 1)
    if len(parts) == 2:
        name_part = parts[0].replace('.', '_')
        safe_name = f"{name_part}.{parts[1]}"
    
    # Limit length
    if len(safe_name) > 255:
        # Preserve extension
        ext = Path(safe_name).suffix
        max_name_len = 255 - len(ext)
        safe_name = safe_name[:max_name_len] + ext
    
    return safe_name


# Export all security functions
__all__ = [
    'sanitize_poam_id',
    'sanitize_excel_value',
    'sanitize_filename',
    'validate_attachment_file',
    'validate_csv_size',
    'validate_csv_integrity',
    'validate_snapshot_schema',
    'calculate_file_hash',
    'log_security_event',
    'MAX_CSV_SIZE',
    'MAX_ATTACHMENT_SIZE',
    'MAX_ROWS',
    'ALLOWED_ATTACHMENT_EXTS',
    'BLOCKED_EXTS',
]

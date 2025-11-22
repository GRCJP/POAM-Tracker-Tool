"""
Validation and error handling utilities for POA&M processing.
Provides robust input validation and error recovery mechanisms.
"""

import logging
from pathlib import Path
from typing import Optional, Tuple, Dict, Any
import pandas as pd

logger = logging.getLogger(__name__)


class ValidationError(Exception):
    """Custom exception for validation failures."""
    pass


class CSVValidationError(ValidationError):
    """Exception for CSV-specific validation failures."""
    pass


class DataFrameValidationError(ValidationError):
    """Exception for DataFrame validation failures."""
    pass


def validate_csv_file(csv_path: Path) -> Tuple[bool, Optional[str]]:
    """
    Validate that a CSV file exists and is readable.
    
    Args:
        csv_path: Path to the CSV file
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    try:
        if not csv_path.exists():
            return False, f"File not found: {csv_path}"
        
        if not csv_path.is_file():
            return False, f"Path is not a file: {csv_path}"
        
        if csv_path.suffix.lower() != '.csv':
            logger.warning(f"File does not have .csv extension: {csv_path}")
        
        # Try to open and read first line
        try:
            with open(csv_path, 'r', encoding='utf-8', errors='ignore') as f:
                first_line = f.readline()
                if not first_line:
                    return False, "File is empty"
        except Exception as e:
            return False, f"Cannot read file: {e}"
        
        return True, None
        
    except Exception as e:
        logger.error(f"Unexpected error validating CSV file: {e}", exc_info=True)
        return False, f"Validation error: {e}"


def validate_required_columns(df: pd.DataFrame, required_cols: list[str]) -> Tuple[bool, list[str]]:
    """
    Validate that DataFrame contains required columns.
    
    Args:
        df: DataFrame to validate
        required_cols: List of required column names
        
    Returns:
        Tuple of (is_valid, missing_columns)
    """
    try:
        if df is None or df.empty:
            return False, required_cols
        
        missing = [col for col in required_cols if col not in df.columns]
        return len(missing) == 0, missing
        
    except Exception as e:
        logger.error(f"Error validating columns: {e}", exc_info=True)
        return False, required_cols


def validate_dataframe_not_empty(df: pd.DataFrame, context: str = "DataFrame") -> bool:
    """
    Validate that DataFrame is not None or empty.
    
    Args:
        df: DataFrame to validate
        context: Description for error messages
        
    Returns:
        True if valid, raises DataFrameValidationError otherwise
    """
    if df is None:
        raise DataFrameValidationError(f"{context} is None")
    
    if df.empty:
        raise DataFrameValidationError(f"{context} is empty")
    
    return True


def validate_severity_value(severity: Any) -> str:
    """
    Validate and normalize severity value.
    
    Args:
        severity: Severity value to validate
        
    Returns:
        Normalized severity string
    """
    valid_severities = {"Critical", "High", "Moderate", "Medium", "Low"}
    
    if pd.isna(severity):
        logger.debug("Severity is NA, defaulting to Moderate")
        return "Moderate"
    
    severity_str = str(severity).strip()
    
    # Check if it's already valid
    if severity_str in valid_severities:
        return severity_str
    
    # Try to normalize
    severity_lower = severity_str.lower()
    severity_map = {
        "5": "Critical", "critical": "Critical",
        "4": "High", "high": "High",
        "3": "Moderate", "moderate": "Moderate", "medium": "Moderate",
        "2": "Low", "low": "Low",
        "1": "Low", "info": "Low", "informational": "Low"
    }
    
    normalized = severity_map.get(severity_lower)
    if normalized:
        return normalized
    
    logger.warning(f"Unknown severity value: {severity_str}, defaulting to Moderate")
    return "Moderate"


def validate_date_value(date_val: Any, field_name: str = "date") -> Optional[pd.Timestamp]:
    """
    Validate and parse date value with comprehensive error handling.
    
    Args:
        date_val: Date value to validate
        field_name: Name of the field for error messages
        
    Returns:
        Parsed date as pd.Timestamp or None
    """
    if pd.isna(date_val) or date_val is None or str(date_val).strip() == "":
        return None
    
    try:
        parsed = pd.to_datetime(date_val, errors='coerce')
        if pd.isna(parsed):
            logger.warning(f"Could not parse {field_name}: {date_val}")
            return None
        return parsed
    except Exception as e:
        logger.warning(f"Error parsing {field_name} '{date_val}': {e}")
        return None


def validate_output_directory(output_dir: Path) -> Tuple[bool, Optional[str]]:
    """
    Validate that output directory exists or can be created.
    
    Args:
        output_dir: Path to output directory
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Test write permissions
        test_file = output_dir / ".write_test"
        try:
            test_file.touch()
            test_file.unlink()
        except Exception as e:
            return False, f"No write permission in directory: {e}"
        
        return True, None
        
    except Exception as e:
        logger.error(f"Error validating output directory: {e}", exc_info=True)
        return False, f"Cannot create or access directory: {e}"


def safe_get_value(row: pd.Series, key: str, default: Any = "") -> Any:
    """
    Safely get value from pandas Series with fallback.
    
    Args:
        row: Pandas Series (DataFrame row)
        key: Column name
        default: Default value if key not found or value is NA
        
    Returns:
        Value from row or default
    """
    try:
        if key not in row.index:
            return default
        
        val = row.get(key, default)
        if pd.isna(val):
            return default
        
        return val
    except Exception as e:
        logger.debug(f"Error getting value for key '{key}': {e}")
        return default


def validate_group_data(group_data: Dict[str, Any]) -> bool:
    """
    Validate that group data has required structure.
    
    Args:
        group_data: Group data dictionary
        
    Returns:
        True if valid, False otherwise
    """
    required_keys = [
        "vulnerabilities",
        "assets",
        "severity_counts",
        "control_family",
        "control_id"
    ]
    
    try:
        for key in required_keys:
            if key not in group_data:
                logger.warning(f"Group data missing required key: {key}")
                return False
        
        if not isinstance(group_data["vulnerabilities"], list):
            logger.warning("Group vulnerabilities is not a list")
            return False
        
        if not isinstance(group_data["assets"], set):
            logger.warning("Group assets is not a set")
            return False
        
        return True
        
    except Exception as e:
        logger.error(f"Error validating group data: {e}", exc_info=True)
        return False


def log_processing_stats(stage: str, **kwargs):
    """
    Log processing statistics in a consistent format.
    
    Args:
        stage: Processing stage name
        **kwargs: Statistics to log
    """
    stats_str = ", ".join([f"{k}={v}" for k, v in kwargs.items()])
    logger.info(f"[{stage}] {stats_str}")


def handle_processing_error(error: Exception, context: str, reraise: bool = False) -> None:
    """
    Handle processing errors with consistent logging.
    
    Args:
        error: Exception that occurred
        context: Context description
        reraise: Whether to re-raise the exception
    """
    logger.error(f"Error in {context}: {error}", exc_info=True)
    
    if reraise:
        raise

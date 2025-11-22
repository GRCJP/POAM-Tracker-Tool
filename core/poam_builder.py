"""
POA&M DataFrame building logic.
Refactored from original_processor.py for better maintainability.
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import pandas as pd

from .config import SYSTEM_CODE, SLA_DAYS, POAM_REMEDIATION_DAYS, DEFAULT_SOURCE, DEFAULT_RESOURCES, STATUS_RULES
from .grouping_helpers import (
    normalize_operating_system,
    assign_poc_by_os,
    get_consolidated_os_list
)
from .validators import safe_get_value, validate_group_data
from .canon import versions_match_at_major_minor, version_is_stricter, qa_emit

logger = logging.getLogger(__name__)

# Track zero-asset POA&Ms for auto-close
ZERO_ASSET_TRACKER = {}


def match_baseline_canonical(
    canonical_key: str,
    group_data: Dict,
    baseline: Dict[str, Dict],
    qa_report: List[Dict]
) -> Tuple[Optional[Dict], bool, Optional[str]]:
    """
    Match current group to baseline using canonical key with soft-match fallback.
    
    Args:
        canonical_key: Canonical key for current group
        group_data: Current group data
        baseline: Baseline snapshot
        qa_report: QA report list
        
    Returns:
        Tuple of (baseline_item, is_soft_match, consolidation_note)
    """
    # Strict match first
    if canonical_key in baseline:
        return baseline[canonical_key], False, None
    
    # Soft match: same product + primary_id, version differs at patch level
    product = group_data.get("product")
    primary_ids = group_data.get("primary_ids", [])
    required_version = group_data.get("required_version")
    
    if not primary_ids:
        return None, False, None
    
    primary_id = primary_ids[0]
    
    # Search baseline for soft matches
    for baseline_key, baseline_item in baseline.items():
        baseline_product = baseline_item.get("product")
        baseline_primary_ids = baseline_item.get("primary_ids", [])
        baseline_version = baseline_item.get("required_version")
        
        if not baseline_primary_ids:
            continue
        
        baseline_primary_id = baseline_primary_ids[0]
        
        # Check if product and primary_id match
        if product == baseline_product and primary_id == baseline_primary_id:
            # Check if versions match at major.minor
            if required_version and baseline_version:
                if versions_match_at_major_minor(required_version, baseline_version):
                    # Soft match found!
                    
                    # Check asset overlap
                    current_assets = set(a.get("asset_id") for a in group_data.get("assets", []))
                    baseline_assets = set(a.get("asset_id") for a in baseline_item.get("assets", []))
                    
                    if current_assets and baseline_assets:
                        overlap = len(current_assets & baseline_assets) / max(len(current_assets), len(baseline_assets))
                        
                        if overlap >= 0.90:  # 90% threshold
                            # Consolidate to stricter version
                            stricter_version = required_version if version_is_stricter(required_version, baseline_version) else baseline_version
                            
                            note = f"Soft match: version {baseline_version} → {stricter_version} (asset overlap: {overlap:.0%})"
                            
                            qa_emit(qa_report, 'VERSION_CONSOLIDATION',
                                    f"Consolidated {baseline_key} with {canonical_key}",
                                    linked_key=canonical_key, severity='INFO',
                                    recommendation=f'Using stricter version requirement: {stricter_version}')
                            
                            return baseline_item, True, note
    
    return None, False, None


def generate_poam_id(sequence: int, year: int) -> str:
    """
    Generate POA&M ID in format FECCI-###-YYYY.
    
    Args:
        sequence: Sequential number
        year: Year
        
    Returns:
        Formatted POA&M ID
    """
    return f"{SYSTEM_CODE}-{sequence:03d}-{year}"


def parse_poam_sequence(poam_id: str) -> Optional[int]:
    """
    Parse sequence number from POA&M ID.
    
    Args:
        poam_id: POA&M ID string
        
    Returns:
        Sequence number or None if invalid format
    """
    try:
        parts = str(poam_id).split('-')
        if len(parts) >= 3 and parts[0] == SYSTEM_CODE and parts[1].isdigit() and len(parts[1]) == 3 and parts[2].isdigit():
            return int(parts[1])
    except Exception as e:
        logger.debug(f"Could not parse POA&M ID '{poam_id}': {e}")
    return None


def determine_next_sequence(baseline: Optional[Dict[str, Dict]]) -> int:
    """
    Determine next sequential POA&M ID from baseline.
    
    Args:
        baseline: Baseline snapshot dictionary
        
    Returns:
        Next sequence number
    """
    if not baseline:
        return 1
    
    try:
        max_seq = 0
        for b in baseline.values():
            sid = b.get("poam_id", "")
            s = parse_poam_sequence(sid)
            if s and s > max_seq:
                max_seq = s
        return max_seq + 1 if max_seq > 0 else 1
    except Exception as e:
        logger.warning(f"Error determining next sequence: {e}")
        return 1


def determine_group_severity(group_data: Dict) -> str:
    """
    Determine the overall severity for a group.
    
    Logic:
    - If ANY Critical findings exist -> Critical
    - If ANY High findings exist (and no Critical) -> High
    - Otherwise use majority rule between Moderate/Low
    
    This ensures critical/high findings are never downgraded, while
    moderate/low findings use majority voting.
    
    Args:
        group_data: Group data dictionary
        
    Returns:
        Determined severity level
    """
    severity_counts = group_data.get("severity_counts", {})
    
    try:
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
            
    except Exception as e:
        logger.warning(f"Error determining group severity: {e}")
    
    return "Moderate"


def calculate_sla_due_date(severity: str, base_date) -> datetime.date:
    """
    Calculate SLA due date based on severity and base date.
    
    Args:
        severity: Severity level
        base_date: Base date for calculation
        
    Returns:
        SLA due date
    """
    if not base_date:
        base_date = datetime.now().date()
    
    sla_days = SLA_DAYS.get(severity, 90)
    return base_date + timedelta(days=sla_days)


def determine_status_enhanced(
    canonical_key: str,
    baseline_item: Optional[Dict],
    current_asset_count: int,
    due_date,
    severity: str,
    qa_report: List[Dict]
) -> Tuple[str, str, Optional[str]]:
    """
    Enhanced status determination with canonical key matching.
    
    Args:
        canonical_key: Canonical key for this vulnerability
        baseline_item: Baseline entry (if exists)
        current_asset_count: Number of assets in current scan
        due_date: Scheduled completion date
        severity: Severity level
        qa_report: QA report list for emitting issues
        
    Returns:
        Tuple of (status, change_type, note)
    """
    today = datetime.now().date()
    
    # Rule 1: Not in baseline → NEW
    if not baseline_item:
        return "Ongoing / In Process", "Created (new)", None
    
    baseline_status = baseline_item.get("status", "")
    baseline_asset_count = baseline_item.get("asset_count", 0)
    
    # Rule 6: Reopened (was Completed, now detected again)
    if baseline_status == "Completed" and current_asset_count > 0:
        completion_date = baseline_item.get("completion_date", "unknown")
        note = f"Previously closed on {completion_date}, reopened on {today}"
        qa_emit(qa_report, 'STATUS_MISMATCH',
                f"Closed POA&M detected again: {canonical_key}",
                linked_key=canonical_key, severity='WARNING',
                recommendation='Review why vulnerability returned - patch rollback?')
        return "Ongoing / In Process", "Reopened", note
    
    # Rule 7: Auto-close (zero assets for N scans)
    if current_asset_count == 0:
        # Track zero-asset count
        if canonical_key not in ZERO_ASSET_TRACKER:
            ZERO_ASSET_TRACKER[canonical_key] = 1
        else:
            ZERO_ASSET_TRACKER[canonical_key] += 1
        
        zero_count = ZERO_ASSET_TRACKER[canonical_key]
        threshold = 3  # Configurable
        
        if zero_count >= threshold:
            note = f"No affected assets for {zero_count} consecutive scans"
            qa_emit(qa_report, 'AUTO_CLOSE_PROPOSED',
                    f"POA&M {canonical_key} has zero assets for {zero_count} scans",
                    linked_key=canonical_key, severity='INFO',
                    recommendation='Review and mark as Completed if appropriate')
            return "Completed", "Auto-closed (zero assets)", note
        else:
            # Still in grace period
            return baseline_status, "No change (zero assets, grace period)", f"Zero assets for {zero_count} scans"
    else:
        # Reset zero-asset counter if assets detected
        if canonical_key in ZERO_ASSET_TRACKER:
            del ZERO_ASSET_TRACKER[canonical_key]
    
    # Rule 4: Risk Accepted persists
    if baseline_status == "Risk Accepted":
        return "Risk Accepted", "No change", None
    
    # Rule 3: Past due date
    if due_date and today > due_date:
        return "Delayed (Old)", "Status change (overdue)", None
    
    # Rule 2: Existing, still active
    if current_asset_count != baseline_asset_count:
        change_type = f"Asset count changed ({baseline_asset_count} → {current_asset_count})"
        return "Ongoing / In Process", change_type, None
    
    return "Ongoing / In Process", "No change", None


def determine_status(row: pd.Series, first_detected_date, severity: str) -> str:
    """
    DEPRECATED: Old status determination logic.
    Use determine_status_enhanced() for canonical key-based status tracking.
    
    Kept for backward compatibility.
    
    Determine finding status based on first detected date and SLA timeframes.
    
    Args:
        row: Vulnerability row data
        first_detected_date: First detection date
        severity: Severity level
        
    Returns:
        Status string
    """
    today = datetime.now().date()
    
    try:
        # Check if marked as ignored - should be Risk Accepted
        if safe_get_value(row, "ignored", False) or safe_get_value(row, "Ignored", False):
            return "Risk Accepted"
        
        # Check for false positive indicators
        if safe_get_value(row, "False Positive", False):
            return "False Positive"
        
        results = str(safe_get_value(row, "Results", "")).lower()
        for keyword in STATUS_RULES.get("false_positive_keywords", []):
            if keyword in results:
                return "False Positive"
        
        # Check for risk accepted indicators
        for keyword in STATUS_RULES.get("risk_accepted_keywords", []):
            if keyword in results:
                return "Risk Accepted"
        
        # Calculate if past SLA based on first detected date
        if first_detected_date:
            sla_days = SLA_DAYS.get(severity, 90)
            sla_due_date = first_detected_date + timedelta(days=sla_days)
            
            if today > sla_due_date:
                days_overdue = (today - sla_due_date).days
                # All overdue items go to Overdue status
                return "Overdue - Needs Review"
        
        return "Ongoing / In Process"
        
    except Exception as e:
        logger.warning(f"Error determining status: {e}")
        return "Ongoing / In Process"


def create_milestones(group_name: str, vulnerability_count: int) -> str:
    """
    Create milestone text based on group characteristics.
    
    Args:
        group_name: Name of vulnerability group
        vulnerability_count: Number of vulnerabilities in group
        
    Returns:
        Milestone text
    """
    base_milestones = [
        "1. Identify affected assets and validate vulnerability applicability",
        "2. Obtain, test, and schedule vendor patch or mitigation",
        "3. Deploy patch or mitigation across affected assets and verify resolution"
    ]
    
    if vulnerability_count > 10:
        base_milestones.insert(1, "1.5. Prioritize vulnerabilities by risk and asset criticality")
    
    return " | ".join(base_milestones)


def build_finding_description(first_vuln: Dict, vulnerability_name: str) -> str:
    """
    Build finding description from vulnerability data.
    
    Args:
        first_vuln: First vulnerability in group
        vulnerability_name: Name of vulnerability group
        
    Returns:
        Finding description (max 800 chars)
    """
    try:
        cve_desc = first_vuln.get("cve_description", "")
        if cve_desc and cve_desc.lower() not in ["", "nan", "none"]:
            finding_description = cve_desc
        else:
            finding_description = vulnerability_name
        
        # Add threat information if available
        results = first_vuln.get("results", "")
        if results and len(results) > 50:
            import re
            results_clean = re.sub(r'<[^>]+>', '', results)
            finding_description += f" Threat: {results_clean[:200]}..."
        
        return finding_description[:800]
        
    except Exception as e:
        logger.warning(f"Error building finding description: {e}")
        return vulnerability_name[:800]


def calculate_asset_os_breakdown(group_data: Dict) -> Dict[str, int]:
    """
    Calculate unique asset count breakdown by OS.
    
    Args:
        group_data: Group data dictionary
        
    Returns:
        Dictionary mapping clean OS names to asset counts
    """
    asset_to_os = {}
    
    try:
        # First, map each asset to its OS
        for vuln in group_data.get("vulnerabilities", []):
            asset_name = vuln.get("asset_name", "") or vuln.get("asset", "")
            os_name = vuln.get("operating_system", "Unknown")
            if asset_name and asset_name not in asset_to_os:
                asset_to_os[asset_name] = normalize_operating_system(os_name)
        
        # Count unique assets per OS
        asset_os_breakdown = {}
        for asset, os_type in asset_to_os.items():
            clean_os = {
                "Windows_10": "Windows 10",
                "Windows_11": "Windows 11", 
                "Windows_Server": "Windows Server",
                "Windows_Legacy": "Windows Legacy",
                "macOS": "macOS",
                "Amazon_Linux": "Amazon Linux",
                "Red_Hat_Linux": "Red Hat Linux",
                "Oracle_Linux": "Oracle Linux", 
                "Ubuntu_Linux": "Ubuntu Linux",
                "Linux": "Linux",
                "VMware_ESXi": "VMware ESXi",
                "Cisco_IOS": "Cisco IOS",
                "Cisco_Device": "Cisco Device"
            }.get(os_type, os_type.replace("_", " "))
            
            asset_os_breakdown[clean_os] = asset_os_breakdown.get(clean_os, 0) + 1
        
        return asset_os_breakdown
        
    except Exception as e:
        logger.warning(f"Error calculating asset OS breakdown: {e}")
        return {}


def build_poam_row(
    group_key: str,
    group_data: Dict,
    poam_id: str,
    baseline_item: Optional[Dict],
    today: datetime.date,
    change_rows: List[Dict]
) -> Optional[Dict]:
    """
    Build a single POA&M row from group data.
    
    Args:
        group_key: Group key identifier
        group_data: Group data dictionary
        poam_id: POA&M ID
        baseline_item: Baseline data for this group (if exists)
        today: Current date
        change_rows: List to append change log entries
        
    Returns:
        POA&M row dictionary or None if not eligible
    """
    try:
        # Validate group data
        if not validate_group_data(group_data):
            logger.warning(f"Invalid group data for key: {group_key}")
            return None
        
        severity = determine_group_severity(group_data)
        base_date = group_data.get("last_detected") or today
        sla_due_date = calculate_sla_due_date(severity, base_date)
        
        # Get vulnerability details
        vulnerabilities = group_data.get("vulnerabilities", [])
        if not vulnerabilities:
            logger.warning(f"No vulnerabilities in group: {group_key}")
            return None
        
        first_vuln = vulnerabilities[0]
        vuln_titles = [v.get("title", "") for v in vulnerabilities]
        
        # Extract OS and application pattern from group key
        # Handle risk accepted suffix
        is_risk_accepted = group_key.endswith("_RISK_ACCEPTED")
        clean_group_key = group_key.replace("_RISK_ACCEPTED", "") if is_risk_accepted else group_key
        
        # Use templated title if available (canonical key system), otherwise format group key
        if "templated_title" in group_data:
            vulnerability_name = group_data["templated_title"]
        else:
            vulnerability_name = clean_group_key.replace("_", " ")
        
        if is_risk_accepted:
            vulnerability_name = f"{vulnerability_name} (Risk Accepted)"
        
        # Get POC assignment based on consolidated OS list
        # Use the consolidated OS string which has all OS types from the group
        consolidated_os = get_consolidated_os_list(group_data.get("vulnerabilities", []))
        poc = assign_poc_by_os(consolidated_os)
        
        # Build finding description
        finding_description = build_finding_description(first_vuln, vulnerability_name)
        
        # Determine scan SLA threshold crossing
        first_detected = group_data.get("first_detected")
        sla_days = SLA_DAYS.get(severity, 90)
        scan_threshold_date = (first_detected + timedelta(days=sla_days)) if first_detected else today
        
        # Initial status from scan context
        status_scan = determine_status(first_vuln, first_detected, severity)
        
        # Force Risk Accepted status for risk accepted POAMs (group key has _RISK_ACCEPTED suffix)
        if is_risk_accepted:
            status_scan = "Risk Accepted"
        
        # Determine if this group should become (or remain) a POA&M
        eligible_for_poam = (today >= scan_threshold_date) or (status_scan == "Risk Accepted")
        if not eligible_for_poam:
            return None
        
        # Baseline merge: preserve initial date if exists
        initial_scheduled_completion_date = None
        status = "Ongoing / In Process"
        
        if baseline_item and baseline_item.get("initial_scheduled_completion_date"):
            # Existing POA&M
            initial_scheduled_completion_date = baseline_item.get("initial_scheduled_completion_date")
            try:
                poam_due = pd.to_datetime(initial_scheduled_completion_date, errors="coerce").date()
            except Exception:
                poam_due = today
            
            if status_scan == "Risk Accepted":
                status = "Risk Accepted"
            else:
                if today > poam_due:
                    # All overdue items use same status
                    status = "Overdue - Needs Review"
                else:
                    status = "Ongoing / In Process"
            
            # Reset due date for aged findings
            if status == "Overdue - Needs Review":
                poam_days = POAM_REMEDIATION_DAYS.get(severity, 60)
                if (not initial_scheduled_completion_date) or (poam_due <= today):
                    new_due = (today + timedelta(days=poam_days)).strftime("%m/%d/%Y")
                    change_rows.append({
                        "Timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        "POAM ID": baseline_item.get("poam_id", poam_id),
                        "Group Key": group_key,
                        "Change Type": "DueDateReset",
                        "Field": "Initial Scheduled Completion Date",
                        "Old Value": initial_scheduled_completion_date or "",
                        "New Value": new_due,
                    })
                    initial_scheduled_completion_date = new_due
            
            # Enforce aged status if First Detected is older than 120 days
            if status != "Risk Accepted" and first_detected and (today - first_detected).days > 120:
                status = "Overdue - Needs Review"
            
            # Track status change vs baseline
            old_status = baseline_item.get("finding_status")
            if old_status and old_status != status:
                change_rows.append({
                    "Timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    "POAM ID": baseline_item.get("poam_id", poam_id),
                    "Group Key": group_key,
                    "Change Type": "StatusChanged",
                    "Field": "Finding Status",
                    "Old Value": old_status,
                    "New Value": status,
                })
        else:
            # New POA&M - use remediation timeline based on severity
            poam_days = POAM_REMEDIATION_DAYS.get(severity, 60)
            poam_due = today + timedelta(days=poam_days)
            initial_scheduled_completion_date = poam_due.strftime("%m/%d/%Y")
            
            if status_scan == "Risk Accepted":
                status = "Risk Accepted"
            else:
                if first_detected and (today - first_detected).days > 120:
                    status = "Overdue - Needs Review"
                else:
                    status = "Ongoing / In Process"
            
            # Record creation in change log
            if baseline_item is None:
                change_rows.append({
                    "Timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    "POAM ID": poam_id,
                    "Group Key": group_key,
                    "Change Type": "Created",
                    "Field": "Finding",
                    "Old Value": "",
                    "New Value": vulnerability_name,
                })
        
        # Build comments
        comments = ""
        if "Overdue" in status:
            comments = (
                "This POA&M is overdue and requires review for risk acceptance, "
                "timeline extension, or remediation prioritization."
            )
        
        # Create POA&M row
        row_dict = {
            "Finding Identifier": poam_id,
            "Control Family": group_data.get("control_family", "SI"),
            "Control ID": group_data.get("control_id", "SI-2"),
            "Vulnerability Name": vulnerability_name,
            "Finding Description": finding_description,
            "Finding Source": DEFAULT_SOURCE,
            "POC": poc,
            "Resources Required": DEFAULT_RESOURCES,
            "Initial Scheduled Completion Date": initial_scheduled_completion_date,
            "Milestones With Completion Dates": create_milestones(vulnerability_name, len(vuln_titles)),
            "Changes to Milestones with Completion Dates": "",
            "Updated Scheduled Completion Date": "",
            "Actual Completion Date": "",
            "Finding Status": status,
            "Risk Level": severity,
            "TruRisk Score": float(group_data.get("max_trurisk", 0) or 0),
            "Notes": "",
            "Mitigation": first_vuln.get("solution", group_data.get("solution", "Apply vendor-recommended patches and security updates.")),
            "Operating System": get_consolidated_os_list(group_data.get("operating_systems", set())),
            "Comments": comments,
            # Helper extras
            "Group Key": group_key,
            "Unique Assets": len(group_data.get("assets", set())),
            "Vulnerability Count": len(vulnerabilities)
        }
        
        return row_dict
        
    except Exception as e:
        logger.error(f"Error building POA&M row for group {group_key}: {e}", exc_info=True)
        return None

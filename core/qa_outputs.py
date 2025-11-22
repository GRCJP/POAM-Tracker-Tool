#!/usr/bin/env python3
"""
QA Output Generation
Creates poam_candidates.csv, poam_actions.csv, and qa_report.csv
"""
import pandas as pd
from pathlib import Path
from datetime import datetime
from typing import Dict, List
import logging

logger = logging.getLogger(__name__)


def generate_poam_candidates_csv(groups: Dict[str, Dict], output_dir: Path) -> Path:
    """
    Generate poam_candidates.csv showing all grouped vulnerabilities.
    
    Args:
        groups: Dictionary of grouped vulnerabilities by canonical key
        output_dir: Directory to save CSV
        
    Returns:
        Path to saved CSV file
    """
    rows = []
    
    for canonical_key, group_data in groups.items():
        primary_ids = group_data.get('primary_ids', [])
        primary_id = primary_ids[0] if primary_ids else 'UNKNOWN'
        
        rows.append({
            'canonical_key': canonical_key,
            'product': group_data.get('product', ''),
            'primary_id': primary_id,
            'required_version': group_data.get('required_version', 'n/a'),
            'asset_count': group_data.get('asset_count', 0),
            'templated_title': group_data.get('templated_title', ''),
            'severity': determine_highest_severity(group_data.get('severity_counts', {})),
            'first_detected': group_data.get('first_detected', ''),
            'last_detected': group_data.get('last_detected', ''),
        })
    
    # Sort by asset count descending
    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values('asset_count', ascending=False)
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    output_path = output_dir / f'poam_candidates_{timestamp}.csv'
    df.to_csv(output_path, index=False)
    
    logger.info(f"Generated poam_candidates.csv: {output_path} ({len(df)} entries)")
    
    return output_path


def generate_poam_actions_csv(
    current_groups: Dict[str, Dict],
    baseline: Dict[str, Dict],
    output_dir: Path
) -> Path:
    """
    Generate poam_actions.csv showing what changed between baseline and current scan.
    
    Args:
        current_groups: Current scan groups
        baseline: Baseline snapshot
        output_dir: Directory to save CSV
        
    Returns:
        Path to saved CSV file
    """
    rows = []
    
    # Track which baseline items were matched
    matched_baseline_keys = set()
    
    for canonical_key, group_data in current_groups.items():
        baseline_item = baseline.get(canonical_key) if baseline else None
        
        if not baseline_item:
            # CREATE: New vulnerability
            rows.append({
                'action': 'CREATE_POAM',
                'poam_id': 'NEW',
                'canonical_key': canonical_key,
                'templated_title': group_data.get('templated_title', ''),
                'assets_added': group_data.get('asset_count', 0),
                'assets_removed': 0,
                'reason': 'New vulnerability detected',
                'details': f"First seen {group_data.get('first_detected', 'today')}"
            })
        else:
            matched_baseline_keys.add(canonical_key)
            
            # UPDATE or NOOP
            current_asset_count = group_data.get('asset_count', 0)
            baseline_asset_count = baseline_item.get('asset_count', 0)
            
            if current_asset_count != baseline_asset_count:
                # UPDATE: Asset count changed
                added = max(0, current_asset_count - baseline_asset_count)
                removed = max(0, baseline_asset_count - current_asset_count)
                
                rows.append({
                    'action': 'UPDATE_POAM',
                    'poam_id': baseline_item.get('poam_id', 'UNKNOWN'),
                    'canonical_key': canonical_key,
                    'templated_title': group_data.get('templated_title', ''),
                    'assets_added': added,
                    'assets_removed': removed,
                    'reason': 'Asset changes',
                    'details': f"Count: {baseline_asset_count} → {current_asset_count}"
                })
            else:
                # NOOP: No changes
                rows.append({
                    'action': 'NOOP',
                    'poam_id': baseline_item.get('poam_id', 'UNKNOWN'),
                    'canonical_key': canonical_key,
                    'templated_title': group_data.get('templated_title', ''),
                    'assets_added': 0,
                    'assets_removed': 0,
                    'reason': 'No changes',
                    'details': f"Asset count stable at {current_asset_count}"
                })
    
    # CLOSE: Items in baseline but not in current scan
    if baseline:
        for baseline_key, baseline_item in baseline.items():
            if baseline_key not in matched_baseline_keys:
                rows.append({
                    'action': 'CLOSE_POAM',
                    'poam_id': baseline_item.get('poam_id', 'UNKNOWN'),
                    'canonical_key': baseline_key,
                    'templated_title': baseline_item.get('templated_title', ''),
                    'assets_added': 0,
                    'assets_removed': baseline_item.get('asset_count', 0),
                    'reason': 'Not detected in current scan',
                    'details': f"Last detected {baseline_item.get('last_detected', 'unknown')}"
                })
    
    df = pd.DataFrame(rows)
    
    # Sort by action priority: CREATE, UPDATE, CLOSE, NOOP
    action_order = {'CREATE_POAM': 0, 'UPDATE_POAM': 1, 'CLOSE_POAM': 2, 'NOOP': 3}
    if not df.empty:
        df['_sort'] = df['action'].map(action_order)
        df = df.sort_values('_sort').drop('_sort', axis=1)
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    output_path = output_dir / f'poam_actions_{timestamp}.csv'
    df.to_csv(output_path, index=False)
    
    logger.info(f"Generated poam_actions.csv: {output_path} ({len(df)} entries)")
    
    return output_path


def generate_qa_report_csv(qa_report: List[Dict], output_dir: Path) -> Path:
    """
    Generate qa_report.csv showing quality assurance issues.
    
    Args:
        qa_report: List of QA entries
        output_dir: Directory to save CSV
        
    Returns:
        Path to saved CSV file
    """
    if not qa_report:
        # Create empty report
        qa_report = [{
            'type': 'NO_ISSUES',
            'severity': 'INFO',
            'detail': 'No quality assurance issues detected',
            'linked_key': '',
            'linked_poam_id': '',
            'recommendation': 'Proceed with baseline save'
        }]
    
    df = pd.DataFrame(qa_report)
    
    # Sort by severity: BLOCKER, WARNING, INFO
    severity_order = {'BLOCKER': 0, 'WARNING': 1, 'INFO': 2}
    if not df.empty and 'severity' in df.columns:
        df['_sort'] = df['severity'].map(severity_order).fillna(3)
        df = df.sort_values('_sort').drop('_sort', axis=1)
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    output_path = output_dir / f'qa_report_{timestamp}.csv'
    df.to_csv(output_path, index=False)
    
    # Count issues by severity
    if 'severity' in df.columns:
        blocker_count = len(df[df['severity'] == 'BLOCKER'])
        warning_count = len(df[df['severity'] == 'WARNING'])
        info_count = len(df[df['severity'] == 'INFO'])
        
        logger.info(f"Generated qa_report.csv: {output_path}")
        logger.info(f"  BLOCKER: {blocker_count}, WARNING: {warning_count}, INFO: {info_count}")
        
        if blocker_count > 0:
            logger.error(f"⚠️  {blocker_count} BLOCKER issue(s) found - review before saving baseline!")
    else:
        logger.info(f"Generated qa_report.csv: {output_path} ({len(df)} entries)")
    
    return output_path


def determine_highest_severity(severity_counts: Dict[str, int]) -> str:
    """Determine highest severity from counts."""
    severity_order = ["Critical", "High", "Moderate", "Low"]
    for severity in severity_order:
        if severity_counts.get(severity, 0) > 0:
            return severity
    return "Moderate"


def generate_all_qa_outputs(
    current_groups: Dict[str, Dict],
    baseline: Dict[str, Dict],
    qa_report: List[Dict],
    output_dir: Path
) -> Dict[str, Path]:
    """
    Generate all QA output files.
    
    Args:
        current_groups: Current scan groups
        baseline: Baseline snapshot
        qa_report: QA report entries
        output_dir: Directory to save files
        
    Returns:
        Dictionary mapping output type to file path
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    
    outputs = {}
    
    try:
        outputs['candidates'] = generate_poam_candidates_csv(current_groups, output_dir)
    except Exception as e:
        logger.error(f"Failed to generate poam_candidates.csv: {e}")
    
    try:
        outputs['actions'] = generate_poam_actions_csv(current_groups, baseline, output_dir)
    except Exception as e:
        logger.error(f"Failed to generate poam_actions.csv: {e}")
    
    try:
        outputs['qa_report'] = generate_qa_report_csv(qa_report, output_dir)
    except Exception as e:
        logger.error(f"Failed to generate qa_report.csv: {e}")
    
    return outputs

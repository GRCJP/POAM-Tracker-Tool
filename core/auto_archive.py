#!/usr/bin/env python3
"""
Auto-Archive System for POA&M Tool
Automatically archives old reports when limit is reached
"""
import shutil
from pathlib import Path
from datetime import datetime
import json

# Configuration
MAX_ACTIVE_REPORTS = 15
ARCHIVE_FOLDER = Path('reports/archive')
REPORTS_FOLDER = Path('reports')
BASELINES_FOLDER = Path('reports/baselines')

def get_report_timestamp(report_path):
    """Extract timestamp from report filename."""
    try:
        # POAM_20251104_204532.xlsx -> 20251104_204532
        timestamp_str = report_path.stem.replace('POAM_', '')
        return datetime.strptime(timestamp_str, '%Y%m%d_%H%M%S')
    except:
        try:
            # POAM_2025-11-04_204532.xlsx -> 2025-11-04_204532
            timestamp_str = report_path.stem.replace('POAM_', '')
            return datetime.strptime(timestamp_str, '%Y-%m-%d_%H%M%S')
        except:
            return datetime.fromtimestamp(report_path.stat().st_mtime)

def auto_archive_reports(max_reports=MAX_ACTIVE_REPORTS):
    """
    Automatically archive old reports when limit is exceeded.
    Keeps the most recent N reports active.
    """
    if not REPORTS_FOLDER.exists():
        return {'archived': 0, 'message': 'No reports folder found'}
    
    # Get all POAM reports
    report_files = list(REPORTS_FOLDER.glob('POAM_*.xlsx'))
    
    if len(report_files) <= max_reports:
        return {
            'archived': 0,
            'active_count': len(report_files),
            'message': f'Only {len(report_files)} reports. No archiving needed.'
        }
    
    # Sort by timestamp (newest first)
    report_files.sort(key=get_report_timestamp, reverse=True)
    
    # Reports to archive (everything after the limit)
    reports_to_archive = report_files[max_reports:]
    
    # Create archive folder with timestamp
    archive_timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    archive_dir = ARCHIVE_FOLDER / f'archive_{archive_timestamp}'
    archive_dir.mkdir(parents=True, exist_ok=True)
    
    archived_count = 0
    archived_items = []
    
    for report_path in reports_to_archive:
        try:
            # Archive the report
            shutil.move(str(report_path), str(archive_dir / report_path.name))
            archived_items.append(report_path.name)
            archived_count += 1
            
            # Archive corresponding summary file
            summary_pattern = report_path.stem.replace('POAM_', 'summary_') + '.json'
            summary_path = REPORTS_FOLDER / summary_pattern
            if summary_path.exists():
                shutil.move(str(summary_path), str(archive_dir / summary_path.name))
                archived_count += 1
            
            # Archive corresponding baseline snapshot
            baseline_pattern = report_path.stem.replace('POAM_', 'snapshot_') + '.json'
            baseline_path = BASELINES_FOLDER / baseline_pattern
            if baseline_path.exists():
                shutil.move(str(baseline_path), str(archive_dir / 'baselines' / baseline_path.name))
                (archive_dir / 'baselines').mkdir(exist_ok=True)
                archived_count += 1
                
        except Exception as e:
            print(f"Error archiving {report_path.name}: {e}")
    
    # Create archive manifest
    manifest = {
        'archived_at': datetime.now().isoformat(),
        'archived_count': len(archived_items),
        'reports': archived_items,
        'reason': f'Auto-archive: exceeded {max_reports} report limit'
    }
    
    manifest_path = archive_dir / 'manifest.json'
    manifest_path.write_text(json.dumps(manifest, indent=2))
    
    return {
        'archived': archived_count,
        'active_count': len(report_files) - len(reports_to_archive),
        'archive_path': str(archive_dir),
        'message': f'Archived {len(archived_items)} reports to {archive_dir.name}'
    }

def list_archives():
    """List all available archives."""
    if not ARCHIVE_FOLDER.exists():
        return []
    
    archives = []
    for archive_dir in sorted(ARCHIVE_FOLDER.glob('archive_*'), reverse=True):
        manifest_path = archive_dir / 'manifest.json'
        if manifest_path.exists():
            try:
                manifest = json.loads(manifest_path.read_text())
                archives.append({
                    'path': str(archive_dir),
                    'name': archive_dir.name,
                    'archived_at': manifest.get('archived_at'),
                    'count': manifest.get('archived_count', 0),
                    'reports': manifest.get('reports', [])
                })
            except:
                pass
    
    return archives

def restore_from_archive(archive_name, report_names=None):
    """
    Restore reports from an archive.
    If report_names is None, restores all reports from the archive.
    """
    archive_dir = ARCHIVE_FOLDER / archive_name
    
    if not archive_dir.exists():
        return {'error': 'Archive not found'}
    
    restored_count = 0
    
    # Get reports to restore
    if report_names is None:
        # Restore all
        reports_to_restore = list(archive_dir.glob('POAM_*.xlsx'))
    else:
        reports_to_restore = [archive_dir / name for name in report_names if (archive_dir / name).exists()]
    
    for report_path in reports_to_restore:
        try:
            # Restore report
            shutil.move(str(report_path), str(REPORTS_FOLDER / report_path.name))
            restored_count += 1
            
            # Restore summary
            summary_pattern = report_path.stem.replace('POAM_', 'summary_') + '.json'
            summary_path = archive_dir / summary_pattern
            if summary_path.exists():
                shutil.move(str(summary_path), str(REPORTS_FOLDER / summary_path.name))
            
            # Restore baseline
            baseline_pattern = report_path.stem.replace('POAM_', 'snapshot_') + '.json'
            baseline_path = archive_dir / 'baselines' / baseline_pattern
            if baseline_path.exists():
                BASELINES_FOLDER.mkdir(exist_ok=True)
                shutil.move(str(baseline_path), str(BASELINES_FOLDER / baseline_path.name))
                
        except Exception as e:
            print(f"Error restoring {report_path.name}: {e}")
    
    return {
        'restored': restored_count,
        'message': f'Restored {restored_count} reports from {archive_name}'
    }

if __name__ == '__main__':
    # Test the auto-archive
    result = auto_archive_reports()
    print(f"Archive result: {result}")
    
    # List archives
    archives = list_archives()
    print(f"\nAvailable archives: {len(archives)}")
    for archive in archives:
        print(f"  - {archive['name']}: {archive['count']} reports")

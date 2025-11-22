#!/usr/bin/env python3
"""
Migrate existing reports to jobs.json
"""
import json
from pathlib import Path
from datetime import datetime
import uuid

REPORTS_FOLDER = Path('reports')
JOBS_FILE = Path('webapp/jobs.json')

def migrate_existing_reports():
    """Create job entries for existing reports."""
    jobs = {}
    
    # Find all POAM reports
    report_files = sorted(REPORTS_FOLDER.glob('POAM_*.xlsx'), reverse=True)
    
    for report_path in report_files:
        # Extract timestamp from filename: POAM_20251104_204532.xlsx
        filename = report_path.stem
        timestamp_str = filename.replace('POAM_', '')
        
        try:
            # Parse timestamp - try both formats
            try:
                dt = datetime.strptime(timestamp_str, '%Y%m%d_%H%M%S')
            except ValueError:
                dt = datetime.strptime(timestamp_str, '%Y-%m-%d_%H%M%S')
            
            # Create job entry
            job_id = str(uuid.uuid4())
            jobs[job_id] = {
                'id': job_id,
                'filename': f'scan_{timestamp_str}.csv',  # Placeholder filename
                'filepath': '',  # Original CSV no longer available
                'status': 'completed',
                'progress': 100,
                'created_at': dt.isoformat(),
                'completed_at': dt.isoformat(),
                'user': 'migrated',
                'result': {
                    'report_path': str(report_path),
                    'report_filename': report_path.name
                }
            }
        except Exception as e:
            print(f"Skipping {report_path.name}: {e}")
            continue
    
    # Save to jobs.json
    JOBS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(JOBS_FILE, 'w') as f:
        json.dump(jobs, f, indent=2)
    
    print(f"✅ Migrated {len(jobs)} existing reports to jobs.json")
    return len(jobs)

if __name__ == '__main__':
    count = migrate_existing_reports()
    print(f"Found {count} reports")

#!/usr/bin/env python3
"""Test the updated recovery logic"""
import json
from pathlib import Path

# Simulate the updated recovery code
jobs_list = []
processing_jobs = {}

# Load jobs from jobs.json
with open('webapp/jobs.json', 'r') as f:
    processing_jobs = json.load(f)

print(f"Jobs from jobs.json: {len(processing_jobs)}")
for job_id, job in processing_jobs.items():
    jobs_list.append({
        'job_id': job_id,
        'filename': job['filename'],
        'status': job['status'],
        'progress': job['progress'],
        'created_at': job['created_at'],
        'completed_at': job.get('completed_at')
    })
    print(f"  ✓ {job_id}: {job['filename']}")

# Scan for summary files
reports_dir = Path('reports')
recovered_count = 0

if reports_dir.exists():
    for summary_file in reports_dir.glob('summary_*.json'):
        try:
            with open(summary_file, 'r') as f:
                summary_data = json.load(f)
                
                # Extract timestamp from filename as job_id
                filename_parts = summary_file.stem.split('_')
                if len(filename_parts) >= 3:
                    job_id = f"{filename_parts[1]}_{filename_parts[2]}"
                else:
                    job_id = summary_file.stem
                
                # Only add if not already in jobs_list
                if not any(j['job_id'] == job_id for j in jobs_list):
                    generated_at = summary_data.get('generated_at', '')
                    poam_count = len(summary_data.get('poams', []))
                    
                    jobs_list.append({
                        'job_id': job_id,
                        'filename': f"Recovered scan ({poam_count} POA&Ms)",
                        'status': 'completed',
                        'progress': 100,
                        'created_at': generated_at,
                        'completed_at': generated_at
                    })
                    print(f"  📁 Recovered: {job_id} ({poam_count} POA&Ms)")
                    recovered_count += 1
        except Exception as e:
            print(f"  ❌ Error: {summary_file.name}: {e}")

print(f"\n✅ Total jobs: {len(jobs_list)}")
print(f"📊 From memory: {len(processing_jobs)}, Recovered: {recovered_count}")

# Test if we can load summaries
print("\n--- Testing summary file access ---")
for job in jobs_list[:3]:  # Test first 3
    job_id = job['job_id']
    summary_file = reports_dir / f'summary_{job_id}.json'
    if summary_file.exists():
        print(f"  ✓ Can load: {job_id}")
    else:
        print(f"  ❌ Missing: {job_id}")

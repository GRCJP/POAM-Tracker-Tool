#!/usr/bin/env python3
"""Test script to verify job recovery logic"""
import json
from pathlib import Path

# Simulate the recovery code
processing_jobs = {}

# Load jobs from jobs.json
with open('webapp/jobs.json', 'r') as f:
    processing_jobs = json.load(f)

print(f"Jobs from jobs.json: {len(processing_jobs)}")
for job_id in processing_jobs:
    print(f"  - {job_id}: {processing_jobs[job_id]['filename']}")

# Scan for summary files
reports_dir = Path('reports')
recovered_count = 0

if reports_dir.exists():
    for summary_file in reports_dir.glob('summary_*.json'):
        try:
            with open(summary_file, 'r') as f:
                summary_data = json.load(f)
                job_id = summary_data.get('job_id')
                
                if job_id and job_id not in processing_jobs:
                    print(f"  📁 Would recover: {job_id} from {summary_file.name}")
                    recovered_count += 1
                elif job_id:
                    print(f"  ✓ Already have: {job_id}")
                else:
                    print(f"  ⚠️ No job_id in: {summary_file.name}")
        except Exception as e:
            print(f"  ❌ Error reading {summary_file.name}: {e}")

print(f"\nTotal jobs after recovery: {len(processing_jobs) + recovered_count}")
print(f"Would recover: {recovered_count} jobs")

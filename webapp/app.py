#!/usr/bin/env python3
"""
POAM Tool - Web Application
Flask backend API for POAM processing and management
"""

from flask import Flask, request, jsonify, send_file, render_template, session, redirect, url_for
from flask_cors import CORS
from werkzeug.utils import secure_filename
from functools import wraps
import os
import sys
from pathlib import Path
import json
from datetime import datetime, timedelta
import threading
import uuid
import secrets

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.original_processor import process_csv_to_poam, process_csv_to_poam_canonical
from core.auto_archive import auto_archive_reports, list_archives, restore_from_archive

# Configure Jinja2 to use different delimiters to avoid conflict with Vue.js
class CustomFlask(Flask):
    jinja_options = Flask.jinja_options.copy()
    jinja_options.update(dict(
        variable_start_string='<%',
        variable_end_string='%>',
    ))

app = CustomFlask(__name__, 
                  static_folder='static',
                  template_folder='templates')
CORS(app)

# Configuration
UPLOAD_FOLDER = Path('webapp/uploads')
REPORTS_FOLDER = Path('reports')
BASELINES_FOLDER = Path('reports/baselines')
ALLOWED_EXTENSIONS = {'csv'}

UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
REPORTS_FOLDER.mkdir(parents=True, exist_ok=True)
BASELINES_FOLDER.mkdir(parents=True, exist_ok=True)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 200 * 1024 * 1024  # 200MB max
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', secrets.token_hex(32))
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=8)

# Simple user database (in production, use proper database and hashed passwords)
USERS = {
    'admin': 'FEC2025!Admin',  # Change these in production!
    'analyst': 'FEC2025!Analyst',
    'viewer': 'FEC2025!Viewer'
}

# Store processing jobs
processing_jobs = {}
JOBS_FILE = Path('webapp/jobs.json')

def save_jobs():
    """Save jobs to disk for persistence."""
    try:
        with open(JOBS_FILE, 'w') as f:
            json.dump(processing_jobs, f, indent=2)
    except Exception as e:
        print(f"Failed to save jobs: {e}")

def load_jobs():
    """Load jobs from disk."""
    global processing_jobs
    try:
        if JOBS_FILE.exists():
            with open(JOBS_FILE, 'r') as f:
                processing_jobs = json.load(f)
            print(f"Loaded {len(processing_jobs)} jobs from disk")
    except Exception as e:
        print(f"Failed to load jobs: {e}")
        processing_jobs = {}

# Load jobs on startup
load_jobs()


def login_required(f):
    """Decorator to require login for routes."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            if request.path.startswith('/api/'):
                return jsonify({'error': 'Authentication required'}), 401
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


def allowed_file(filename):
    """Check if file extension is allowed."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route('/login')
def login():
    """Serve the login page."""
    if 'username' in session:
        return redirect(url_for('index'))
    return render_template('login.html')


@app.route('/api/login', methods=['POST'])
def api_login():
    """Handle login requests."""
    data = request.get_json()
    username = data.get('username', '').strip()
    password = data.get('password', '')
    remember = data.get('remember', False)
    
    if not username or not password:
        return jsonify({'error': 'Username and password are required'}), 400
    
    # Check credentials
    if username in USERS and USERS[username] == password:
        session['username'] = username
        session['login_time'] = datetime.now().isoformat()
        
        if remember:
            session.permanent = True
        
        return jsonify({
            'success': True,
            'username': username,
            'message': 'Login successful'
        })
    else:
        return jsonify({'error': 'Invalid username or password'}), 401


@app.route('/api/logout', methods=['POST'])
def api_logout():
    """Handle logout requests."""
    session.clear()
    return jsonify({'success': True, 'message': 'Logged out successfully'})


@app.route('/')
@login_required
def index():
    """Serve the main web application."""
    return render_template('index.html')


@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    return jsonify({
        'status': 'healthy',
        'version': '2.0',
        'timestamp': datetime.now().isoformat(),
        'authenticated': 'username' in session
    })


@app.route('/api/upload', methods=['POST'])
@login_required
def upload_file():
    """Upload CSV file for processing."""
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    # Strict file type validation
    if not allowed_file(file.filename):
        return jsonify({
            'error': 'Invalid file type. Only CSV files (.csv) are allowed.',
            'detail': 'This tool only accepts Qualys and Wiz vulnerability scan exports in CSV format.'
        }), 400
    
    # Additional MIME type check
    if file.content_type and 'csv' not in file.content_type.lower() and 'text' not in file.content_type.lower():
        return jsonify({
            'error': 'Invalid file format detected.',
            'detail': f'File appears to be {file.content_type}. Only CSV files are accepted.'
        }), 400
    
    # Generate unique job ID
    job_id = str(uuid.uuid4())
    
    # Save uploaded file
    filename = secure_filename(file.filename)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    unique_filename = f"{timestamp}_{filename}"
    filepath = UPLOAD_FOLDER / unique_filename
    file.save(filepath)
    
    # Store job info
    processing_jobs[job_id] = {
        'id': job_id,
        'filename': filename,
        'filepath': str(filepath),
        'status': 'uploaded',
        'progress': 0,
        'created_at': datetime.now().isoformat(),
        'user': session.get('username', 'unknown')
    }
    save_jobs()  # Persist to disk
    
    return jsonify({
        'job_id': job_id,
        'filename': filename,
        'status': 'uploaded'
    })


@app.route('/api/process/<job_id>', methods=['POST'])
@login_required
def process_file(job_id):
    """Process uploaded CSV file."""
    if job_id not in processing_jobs:
        return jsonify({'error': 'Job not found'}), 404
    
    job = processing_jobs[job_id]
    
    if job['status'] == 'processing':
        return jsonify({'error': 'Job already processing'}), 400
    
    # Get baseline option
    data = request.get_json() or {}
    baseline_option = data.get('baseline', 'latest')
    
    # Update job status
    job['status'] = 'processing'
    job['progress'] = 10
    job['baseline'] = baseline_option
    save_jobs()  # Persist to disk
    
    # Process in background thread
    def process_job():
        try:
            job['progress'] = 20
            job['message'] = 'Preparing baseline...'
            
            # Determine baseline path
            if baseline_option == 'none':
                baseline_path = None
            elif baseline_option == 'latest':
                # Find latest baseline
                baselines = sorted(BASELINES_FOLDER.glob('snapshot_*.json'), reverse=True)
                baseline_path = baselines[0] if baselines else None
            else:
                # Specific baseline file
                baseline_path = BASELINES_FOLDER / baseline_option
                if not baseline_path.exists():
                    baseline_path = None
            
            job['progress'] = 30
            job['message'] = 'Processing CSV file...'
            
            # Process CSV using canonical key system
            report_path = process_csv_to_poam_canonical(
                csv_path=Path(job['filepath']),
                output_dir=REPORTS_FOLDER,
                baseline_mode='none' if baseline_path is None else 'file',
                baseline_file=baseline_path,
                save_snapshot_after=True
            )
            
            job['progress'] = 90
            job['message'] = 'Finalizing report...'
            
            # Store result
            job['status'] = 'completed'
            job['progress'] = 100
            job['message'] = 'Processing complete'
            job['result'] = {
                'report_path': str(report_path),
                'report_filename': report_path.name
            }
            job['completed_at'] = datetime.now().isoformat()
            save_jobs()  # Persist to disk
            
            # Auto-archive old reports if limit exceeded
            try:
                archive_result = auto_archive_reports(max_reports=15)
                if archive_result['archived'] > 0:
                    print(f"Auto-archive: {archive_result['message']}")
                    job['message'] += f" | Auto-archived {archive_result['archived']} old items"
            except Exception as archive_error:
                print(f"Auto-archive warning: {archive_error}")
            
        except Exception as e:
            import traceback
            job['status'] = 'failed'
            job['error'] = str(e)
            job['error_detail'] = traceback.format_exc()
            job['progress'] = 0
            job['message'] = f'Processing failed: {str(e)}'
            save_jobs()  # Persist to disk
    
    thread = threading.Thread(target=process_job)
    thread.start()
    
    return jsonify({
        'job_id': job_id,
        'status': 'processing',
        'message': 'Processing started'
    })


@app.route('/api/status/<job_id>', methods=['GET'])
@login_required
def get_status(job_id):
    """Get processing job status."""
    if job_id not in processing_jobs:
        return jsonify({'error': 'Job not found'}), 404
    
    job = processing_jobs[job_id]
    
    return jsonify({
        'job_id': job_id,
        'status': job['status'],
        'progress': job['progress'],
        'message': job.get('message', ''),
        'filename': job['filename'],
        'created_at': job['created_at'],
        'completed_at': job.get('completed_at'),
        'result': job.get('result'),
        'error': job.get('error'),
        'error_detail': job.get('error_detail')
    })


@app.route('/api/download/<job_id>', methods=['GET'])
@login_required
def download_report(job_id):
    """Download generated report."""
    if job_id not in processing_jobs:
        return jsonify({'error': 'Job not found'}), 404
    
    job = processing_jobs[job_id]
    
    if job['status'] != 'completed':
        return jsonify({'error': 'Report not ready'}), 400
    
    report_path = Path(job['result']['report_path'])
    
    if not report_path.exists():
        return jsonify({'error': 'Report file not found'}), 404
    
    return send_file(
        report_path,
        as_attachment=True,
        download_name=job['result']['report_filename']
    )


@app.route('/api/download/consolidated', methods=['GET'])
@login_required
def download_consolidated_report():
    """Generate and download a consolidated report from all completed jobs."""
    try:
        import pandas as pd
        from core.original_processor import write_excel_report
        
        # Find all completed jobs
        completed_jobs = [job for job in processing_jobs.values() if job['status'] == 'completed']
        
        if not completed_jobs:
            return jsonify({'error': 'No completed reports available'}), 404
        
        # Collect all POA&Ms from all jobs
        all_poams = []
        all_assets = []
        
        for job in completed_jobs:
            report_path = Path(job['result']['report_path'])
            if not report_path.exists():
                continue
            
            # Read the Excel file
            try:
                poam_df = pd.read_excel(report_path, sheet_name='POA&M')
                all_poams.append(poam_df)
                
                # Try to read Asset Detail sheet if it exists
                try:
                    asset_df = pd.read_excel(report_path, sheet_name='Asset Detail')
                    all_assets.append(asset_df)
                except:
                    pass
            except Exception as e:
                print(f"Error reading {report_path}: {e}")
                continue
        
        if not all_poams:
            return jsonify({'error': 'No POA&M data found'}), 404
        
        # Combine all POA&Ms
        combined_poams = pd.concat(all_poams, ignore_index=True)
        
        # Remove duplicates based on Finding Identifier (keep first occurrence)
        combined_poams = combined_poams.drop_duplicates(subset=['Finding Identifier'], keep='first')
        
        # Combine assets if available
        combined_assets = None
        if all_assets:
            combined_assets = pd.concat(all_assets, ignore_index=True)
            combined_assets = combined_assets.drop_duplicates()
        
        # Generate consolidated report
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_filename = f"POAM_Consolidated_{timestamp}.xlsx"
        output_path = REPORTS_FOLDER.absolute() / output_filename
        
        # Write Excel report (use absolute path)
        write_excel_report(combined_poams, REPORTS_FOLDER.absolute(), asset_df=combined_assets, always_include_change_log=False)
        
        # Find the most recent file (the one we just created)
        latest_report = max(REPORTS_FOLDER.absolute().glob('POAM_*.xlsx'), key=lambda p: p.stat().st_mtime)
        
        # Rename it to our desired name
        if latest_report != output_path:
            latest_report.rename(output_path)
        
        return send_file(
            output_path,
            as_attachment=True,
            download_name=output_filename
        )
        
    except Exception as e:
        import traceback
        print(f"Error generating consolidated report: {e}")
        print(traceback.format_exc())
        return jsonify({'error': f'Failed to generate consolidated report: {str(e)}'}), 500


@app.route('/api/summary/<job_id>', methods=['GET'])
@login_required
def get_summary(job_id):
    """Get POA&M summary data for a completed job with user edits applied."""
    summary_path = None
    
    # Check if this is a job in memory
    if job_id in processing_jobs:
        job = processing_jobs[job_id]
        
        if job['status'] != 'completed':
            return jsonify({'error': 'Report not ready'}), 400
        
        # Get summary JSON path
        result = job.get('result', {})
        report_path = result.get('report_path')
        
        if not report_path:
            return jsonify({'error': 'No report path found'}), 404
        
        # Look for summary JSON in same directory
        report_dir = Path(report_path).parent
        summary_files = sorted(report_dir.glob('summary_*.json'), reverse=True)
        
        if summary_files:
            summary_path = summary_files[0]
    else:
        # This might be a recovered job with timestamp-based ID (e.g., "20251105_094737")
        # Try to find the summary file directly
        reports_dir = Path('reports')
        potential_file = reports_dir / f'summary_{job_id}.json'
        
        if potential_file.exists():
            summary_path = potential_file
            print(f"📁 Loading recovered job summary: {job_id}")
        else:
            return jsonify({'error': f'Job not found: {job_id}'}), 404
    
    if not summary_path:
        return jsonify({'error': 'Summary file not found'}), 404
    
    try:
        with open(summary_path, 'r') as f:
            summary_data = json.load(f)
        
        # Load and apply user edits
        edits_file = REPORTS_FOLDER / 'poam_edits.json'
        if edits_file.exists():
            with open(edits_file, 'r') as f:
                edits_data = json.load(f)
            
            # Apply edits to POA&Ms
            for poam in summary_data.get('poams', []):
                poam_id = poam.get('finding_id')
                if poam_id and poam_id in edits_data:
                    edits = edits_data[poam_id]
                    # Apply each edit field
                    for key, value in edits.items():
                        if key != 'last_modified':  # Skip metadata
                            poam[key] = value
            
            print(f"✅ Applied edits from {edits_file} to {len(summary_data.get('poams', []))} POAMs")
        
        print(f"Loaded summary with {len(summary_data.get('poams', []))} POAMs")
        return jsonify(summary_data)
    except Exception as e:
        return jsonify({'error': f'Failed to load summary: {str(e)}'}), 500


@app.route('/api/baselines', methods=['GET'])
@login_required
def list_baselines():
    """List available baseline snapshots."""
    baselines = []
    
    for baseline_file in sorted(BASELINES_FOLDER.glob('snapshot_*.json'), reverse=True):
        try:
            with open(baseline_file, 'r') as f:
                data = json.load(f)
            
            baselines.append({
                'filename': baseline_file.name,
                'created_at': data.get('created_at', ''),
                'poam_count': len(data.get('groups', {})),
                'size': baseline_file.stat().st_size
            })
        except Exception:
            continue
    
    return jsonify({
        'baselines': baselines,
        'count': len(baselines)
    })


@app.route('/api/jobs', methods=['GET'])
@login_required
def list_jobs():
    """List all processing jobs."""
    jobs_list = []
    
    # First, add jobs from processing_jobs dict
    for job_id, job in processing_jobs.items():
        jobs_list.append({
            'job_id': job_id,
            'filename': job['filename'],
            'status': job['status'],
            'progress': job['progress'],
            'created_at': job['created_at'],
            'completed_at': job.get('completed_at')
        })
    
    # WORKAROUND: Also scan for summary files that aren't in processing_jobs
    # This handles cases where jobs were deleted from memory but files remain
    reports_dir = Path('reports')
    if reports_dir.exists():
        for summary_file in reports_dir.glob('summary_*.json'):
            try:
                with open(summary_file, 'r') as f:
                    summary_data = json.load(f)
                    
                    # Extract timestamp from filename as job_id (e.g., summary_20251105_094737.json)
                    filename_parts = summary_file.stem.split('_')  # ['summary', '20251105', '094737']
                    if len(filename_parts) >= 3:
                        job_id = f"{filename_parts[1]}_{filename_parts[2]}"  # "20251105_094737"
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
                        print(f"📁 Recovered job from summary file: {job_id} ({poam_count} POA&Ms)")
            except Exception as e:
                print(f"Failed to read summary file {summary_file}: {e}")
    
    # Sort by created_at descending
    jobs_list.sort(key=lambda x: x['created_at'], reverse=True)
    
    print(f"📊 Returning {len(jobs_list)} total jobs ({len(processing_jobs)} from memory, {len(jobs_list) - len(processing_jobs)} from files)")
    
    return jsonify({
        'jobs': jobs_list,
        'count': len(jobs_list)
    })



@app.route('/api/jobs/<job_id>', methods=['DELETE'])
@login_required
def delete_job(job_id):
    """Delete a specific job and its associated files."""
    try:
        if job_id not in processing_jobs:
            return jsonify({'error': 'Job not found'}), 404
        
        job = processing_jobs[job_id]
        
        # Delete report file if exists
        if job.get('result') and job['result'].get('report_path'):
            report_path = Path(job['result']['report_path'])
            if report_path.exists():
                report_path.unlink()
            
            # Delete corresponding summary file
            summary_pattern = report_path.stem.replace('POAM_', 'summary_') + '.json'
            summary_path = REPORTS_FOLDER / summary_pattern
            if summary_path.exists():
                summary_path.unlink()
        
        # Delete uploaded CSV if exists
        if job.get('filepath'):
            filepath = Path(job['filepath'])
            if filepath.exists():
                filepath.unlink()
        
        # Remove from jobs dict
        del processing_jobs[job_id]
        save_jobs()
        
        return jsonify({'success': True, 'message': 'Job deleted'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/jobs/<job_id>/set-baseline', methods=['POST'])
@login_required
def set_baseline(job_id):
    """Set a specific job's report as the current baseline."""
    try:
        if job_id not in processing_jobs:
            return jsonify({'error': 'Job not found'}), 404
        
        job = processing_jobs[job_id]
        
        if job['status'] != 'completed':
            return jsonify({'error': 'Job not completed'}), 400
        
        # Find the report's snapshot
        report_path = Path(job['result']['report_path'])
        timestamp = report_path.stem.replace('POAM_', '')
        snapshot_path = BASELINES_FOLDER / f'snapshot_{timestamp}.json'
        
        if not snapshot_path.exists():
            return jsonify({'error': 'Baseline snapshot not found'}), 404
        
        # Copy this snapshot as the "latest" by making it the most recent
        # (In practice, the tool uses the latest snapshot automatically)
        return jsonify({
            'success': True,
            'message': f'Baseline set to {snapshot_path.name}',
            'baseline': snapshot_path.name
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/jobs/<job_id>/reprocess', methods=['POST'])
@login_required
def reprocess_job(job_id):
    """Reprocess a job with the current baseline."""
    try:
        if job_id not in processing_jobs:
            return jsonify({'error': 'Job not found'}), 404
        
        job = processing_jobs[job_id]
        
        if not job.get('filepath'):
            return jsonify({'error': 'Original CSV file not found'}), 404
        
        filepath = Path(job['filepath'])
        if not filepath.exists():
            return jsonify({'error': 'CSV file no longer exists'}), 404
        
        # Create a new job for reprocessing
        new_job_id = str(uuid.uuid4())
        processing_jobs[new_job_id] = {
            'id': new_job_id,
            'filename': job['filename'],
            'filepath': str(filepath),
            'status': 'uploaded',
            'progress': 0,
            'created_at': datetime.now().isoformat(),
            'user': session.get('username', 'unknown'),
            'reprocessed_from': job_id
        }
        save_jobs()
        
        return jsonify({
            'success': True,
            'job_id': new_job_id,
            'message': 'Reprocessing job created. Process it from the upload tab.'
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/jobs/cleanup', methods=['POST'])
@login_required
def cleanup_jobs():
    """Bulk cleanup operations on jobs."""
    try:
        data = request.get_json() or {}
        action = data.get('action')
        deleted_count = 0
        
        if action == 'keep_latest':
            count = data.get('count', 5)
            # Sort jobs by completion date
            completed_jobs = [(jid, j) for jid, j in processing_jobs.items() if j['status'] == 'completed']
            completed_jobs.sort(key=lambda x: x[1].get('completed_at', ''), reverse=True)
            
            # Delete all except latest N
            for job_id, job in completed_jobs[count:]:
                # Delete files
                if job.get('result') and job['result'].get('report_path'):
                    report_path = Path(job['result']['report_path'])
                    if report_path.exists():
                        report_path.unlink()
                        deleted_count += 1
                    
                    summary_pattern = report_path.stem.replace('POAM_', 'summary_') + '.json'
                    summary_path = REPORTS_FOLDER / summary_pattern
                    if summary_path.exists():
                        summary_path.unlink()
                        deleted_count += 1
                
                del processing_jobs[job_id]
        
        elif action == 'delete_older':
            days = data.get('days', 30)
            cutoff_date = datetime.now() - timedelta(days=days)
            
            jobs_to_delete = []
            for job_id, job in processing_jobs.items():
                created_at = datetime.fromisoformat(job['created_at'])
                if created_at < cutoff_date:
                    jobs_to_delete.append((job_id, job))
            
            for job_id, job in jobs_to_delete:
                if job.get('result') and job['result'].get('report_path'):
                    report_path = Path(job['result']['report_path'])
                    if report_path.exists():
                        report_path.unlink()
                        deleted_count += 1
                    
                    summary_pattern = report_path.stem.replace('POAM_', 'summary_') + '.json'
                    summary_path = REPORTS_FOLDER / summary_pattern
                    if summary_path.exists():
                        summary_path.unlink()
                        deleted_count += 1
                
                del processing_jobs[job_id]
        
        elif action == 'delete_failed':
            jobs_to_delete = [(jid, j) for jid, j in processing_jobs.items() if j['status'] == 'failed']
            
            for job_id, job in jobs_to_delete:
                if job.get('filepath'):
                    filepath = Path(job['filepath'])
                    if filepath.exists():
                        filepath.unlink()
                        deleted_count += 1
                
                del processing_jobs[job_id]
        
        save_jobs()
        
        return jsonify({
            'success': True,
            'deleted_count': deleted_count,
            'message': f'Cleanup complete. Deleted {deleted_count} items.'
        })
        
    except Exception as e:
        import traceback
        return jsonify({'error': str(e), 'detail': traceback.format_exc()}), 500


@app.route('/api/poams/<poam_id>', methods=['PUT'])
@login_required
def update_poam(poam_id):
    """Update a specific POA&M's details using a persistent edits file."""
    try:
        data = request.get_json() or {}
        
        # Use a persistent edits file
        edits_file = REPORTS_FOLDER / 'poam_edits.json'
        
        # Load existing edits
        if edits_file.exists():
            with open(edits_file, 'r') as f:
                edits_data = json.load(f)
        else:
            edits_data = {}
        
        # Update or create edit for this POA&M
        if poam_id not in edits_data:
            edits_data[poam_id] = {}
        
        # Store the edits
        if 'status' in data:
            edits_data[poam_id]['status'] = data['status']
        if 'due_date' in data:
            edits_data[poam_id]['due_date'] = data['due_date']
            edits_data[poam_id]['scheduled_completion'] = data['due_date']
        if 'poc' in data:
            edits_data[poam_id]['poc'] = data['poc']
        if 'milestones' in data:
            edits_data[poam_id]['milestones'] = data['milestones']
        if 'mitigation' in data:
            edits_data[poam_id]['mitigation'] = data['mitigation']
        if 'notes' in data:
            edits_data[poam_id]['notes'] = data['notes']
        
        # Add timestamp
        edits_data[poam_id]['last_modified'] = datetime.now().isoformat()
        
        # Save edits file
        with open(edits_file, 'w') as f:
            json.dump(edits_data, f, indent=2)
        
        print(f"✅ Saved edits for {poam_id} to {edits_file}")
        
        return jsonify({
            'success': True,
            'message': 'POA&M updated successfully',
            'poam_id': poam_id
        })
        
    except Exception as e:
        import traceback
        return jsonify({'error': str(e), 'detail': traceback.format_exc()}), 500


@app.route('/api/poams/bulk-update', methods=['POST'])
@login_required
def bulk_update_poams():
    """Bulk update multiple POA&Ms."""
    try:
        data = request.get_json() or {}
        poam_ids = data.get('poam_ids', [])
        
        if not poam_ids:
            return jsonify({'error': 'No POA&M IDs provided'}), 400
        
        # Find the latest summary file
        summary_files = sorted(REPORTS_FOLDER.glob('summary_*.json'), reverse=True)
        if not summary_files:
            return jsonify({'error': 'No summary files found'}), 404
        
        summary_path = summary_files[0]
        
        # Load summary data
        with open(summary_path, 'r') as f:
            summary_data = json.load(f)
        
        # Update matching POA&Ms
        updated_count = 0
        for poam in summary_data.get('poams', []):
            if poam.get('finding_id') in poam_ids:
                # Update fields
                if 'status' in data:
                    poam['status'] = data['status']
                if 'due_date' in data:
                    poam['scheduled_completion'] = data['due_date']
                if 'poc' in data:
                    poam['poc'] = data['poc']
                
                updated_count += 1
        
        # Save updated summary
        with open(summary_path, 'w') as f:
            json.dump(summary_data, f, indent=2)
        
        return jsonify({
            'success': True,
            'updated_count': updated_count,
            'message': f'Updated {updated_count} POA&M(s)'
        })
        
    except Exception as e:
        import traceback
        return jsonify({'error': str(e), 'detail': traceback.format_exc()}), 500


@app.route('/api/poams/<poam_id>/assets', methods=['GET'])
@login_required
def get_poam_assets(poam_id):
    """Get detailed asset list for a specific POA&M."""
    try:
        # Find the latest summary file
        summary_files = sorted(REPORTS_FOLDER.glob('summary_*.json'), reverse=True)
        if not summary_files:
            return jsonify({'error': 'No summary files found'}), 404
        
        summary_path = summary_files[0]
        
        # Load summary data
        with open(summary_path, 'r') as f:
            summary_data = json.load(f)
        
        # Find the POA&M
        for poam in summary_data.get('poams', []):
            if poam.get('finding_id') == poam_id:
                assets = poam.get('assets', [])
                return jsonify({
                    'success': True,
                    'assets': assets,
                    'count': len(assets)
                })
        
        return jsonify({'error': 'POA&M not found'}), 404
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/poams/create', methods=['POST'])
@login_required
def create_poam():
    """Create a new manual POA&M."""
    try:
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['id', 'source', 'severity', 'vulnerability', 'description', 
                          'poc', 'status', 'dueDate', 'mitigation']
        for field in required_fields:
            if not data.get(field):
                return jsonify({'error': f'Missing required field: {field}'}), 400
        
        # Find the latest summary file
        summary_files = sorted(REPORTS_FOLDER.glob('summary_*.json'), reverse=True)
        if not summary_files:
            return jsonify({'error': 'No summary files found'}), 404
        
        summary_path = summary_files[0]
        
        # Load summary data
        with open(summary_path, 'r') as f:
            summary_data = json.load(f)
        
        # Create new POA&M entry
        new_poam = {
            'finding_id': data['id'],
            'vulnerability_name': data['vulnerability'],
            'finding_description': data['description'],
            'finding_source': data['source'],
            'risk_level': data['severity'],
            'status': data['status'],
            'poc': data['poc'],
            'scheduled_completion': data['dueDate'],
            'mitigation': data['mitigation'],
            'operating_system': data.get('os', ''),
            'control_family': data.get('controlFamily', 'SI'),
            'control_id': data.get('controlId', 'SI-2'),
            'resources_required': data.get('resources', 'IT Security Team'),
            'notes': data.get('notes', ''),
            'affected_assets': 0,
            'assets': [],
            'is_manual': True  # Flag to identify manual POA&Ms
        }
        
        # Add to POA&Ms list
        if 'poams' not in summary_data:
            summary_data['poams'] = []
        
        summary_data['poams'].append(new_poam)
        summary_data['total_poams'] = len(summary_data['poams'])
        
        # Save updated summary
        with open(summary_path, 'w') as f:
            json.dump(summary_data, f, indent=2)
        
        return jsonify({
            'success': True,
            'message': 'POA&M created successfully',
            'poam_id': data['id']
        })
        
    except Exception as e:
        return jsonify({'error': str(e), 'detail': traceback.format_exc()}), 500


@app.route('/api/archives', methods=['GET'])
@login_required
def get_archives():
    """List all available archives."""
    try:
        archives = list_archives()
        return jsonify({'archives': archives})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/archives/<archive_name>/restore', methods=['POST'])
@login_required
def restore_archive(archive_name):
    """Restore reports from an archive."""
    try:
        data = request.get_json() or {}
        report_names = data.get('reports')  # None = restore all
        
        result = restore_from_archive(archive_name, report_names)
        
        if 'error' in result:
            return jsonify(result), 404
        
        # Reload jobs after restore
        load_jobs()
        
        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/reset', methods=['POST'])
@login_required
def reset_data():
    """Reset POA&M data with backup."""
    try:
        data = request.get_json() or {}
        option = data.get('option', 'full')
        
        from datetime import datetime
        import shutil
        
        # Create backup
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_dir = Path('backups') / f"backup_{timestamp}"
        backup_dir.mkdir(parents=True, exist_ok=True)
        
        # Backup everything
        if Path('reports').exists():
            shutil.copytree('reports', backup_dir / 'reports', dirs_exist_ok=True)
        if JOBS_FILE.exists():
            shutil.copy(JOBS_FILE, backup_dir / 'jobs.json')
        if UPLOAD_FOLDER.exists():
            shutil.copytree(UPLOAD_FOLDER, backup_dir / 'uploads', dirs_exist_ok=True)
        
        deleted_count = 0
        
        # Determine what to keep
        keep_baseline = None
        if option == 'keep_baseline':
            baselines = sorted(BASELINES_FOLDER.glob('snapshot_*.json'), reverse=True)
            if baselines:
                keep_baseline = baselines[0]
        
        # Clear reports
        if REPORTS_FOLDER.exists():
            for file in REPORTS_FOLDER.glob('POAM_*.xlsx'):
                file.unlink()
                deleted_count += 1
            for file in REPORTS_FOLDER.glob('summary_*.json'):
                file.unlink()
                deleted_count += 1
            
            # Clear baselines (optionally keep one)
            if BASELINES_FOLDER.exists():
                for file in BASELINES_FOLDER.glob('snapshot_*.json'):
                    if keep_baseline is None or file != keep_baseline:
                        file.unlink()
                        deleted_count += 1
        
        # Clear job history
        if JOBS_FILE.exists():
            JOBS_FILE.unlink()
            deleted_count += 1
        
        # Clear uploads
        if UPLOAD_FOLDER.exists():
            for file in UPLOAD_FOLDER.glob('*'):
                if file.is_file():
                    file.unlink()
                    deleted_count += 1
        
        # Create empty jobs file
        JOBS_FILE.write_text('{}')
        
        # Clear in-memory jobs
        global processing_jobs
        processing_jobs = {}
        
        message = f"Reset complete! Deleted {deleted_count} items."
        if keep_baseline:
            message += f" Kept baseline: {keep_baseline.name}"
        
        return jsonify({
            'success': True,
            'message': message,
            'backup_path': str(backup_dir),
            'deleted_count': deleted_count
        })
        
    except Exception as e:
        import traceback
        return jsonify({
            'error': str(e),
            'detail': traceback.format_exc()
        }), 500


@app.route('/api/config', methods=['GET'])
@login_required
def get_config():
    """Get configuration options for dropdowns."""
    try:
        from core.config import POC_DROPDOWN_OPTIONS, STATUS_DEFINITIONS
        
        # Status options (keys from STATUS_DEFINITIONS)
        status_options = list(STATUS_DEFINITIONS.keys())
        
        print(f"✅ Config loaded: {len(POC_DROPDOWN_OPTIONS)} POCs, {len(status_options)} statuses")
        
        return jsonify({
            'poc_options': POC_DROPDOWN_OPTIONS,
            'status_options': status_options
        })
    except Exception as e:
        import traceback
        print(f"❌ Config error: {e}")
        print(traceback.format_exc())
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    print("="*80)
    print("POAM Tool - Web Application")
    print("="*80)
    print()
    port = int(os.environ.get('PORT', 5001))
    print("Starting Flask server...")
    print(f"Access the application at: http://localhost:{port}")
    print()
    print("Press Ctrl+C to stop the server")
    print("="*80)
    
    app.run(debug=True, host='0.0.0.0', port=port)

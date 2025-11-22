#!/usr/bin/env python3
"""
Reset POA&M Tool Data - Clean Slate
Clears all reports, baselines, and job history
Allows keeping specific baseline snapshots for reprocessing
"""
import shutil
from pathlib import Path
import json
from datetime import datetime
import sys

def list_available_baselines():
    """List all available baseline snapshots."""
    baselines_dir = Path('reports/baselines')
    if not baselines_dir.exists():
        return []
    
    snapshots = sorted(baselines_dir.glob('snapshot_*.json'), reverse=True)
    return snapshots

def reset_to_baseline(keep_baseline=None, keep_latest_reports=0):
    """
    Reset POA&M data while optionally keeping specific baseline and reports.
    
    Args:
        keep_baseline: Path to baseline snapshot to keep (None = delete all)
        keep_latest_reports: Number of latest reports to keep (0 = delete all)
    """
    
    print("="*70)
    print("POA&M Tool - Data Reset Utility")
    print("="*70)
    print()
    
    # Create backup
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_dir = Path('backups') / f"backup_{timestamp}"
    backup_dir.mkdir(parents=True, exist_ok=True)
    
    print("📦 Creating backup...")
    
    # Backup everything
    if Path('reports').exists():
        shutil.copytree('reports', backup_dir / 'reports', dirs_exist_ok=True)
    if Path('webapp/jobs.json').exists():
        shutil.copy('webapp/jobs.json', backup_dir / 'jobs.json')
    if Path('webapp/uploads').exists():
        shutil.copytree('webapp/uploads', backup_dir / 'uploads', dirs_exist_ok=True)
    
    print(f"✅ Backup saved to: {backup_dir}")
    print()
    
    # Count items to delete
    reports_dir = Path('reports')
    report_count = len(list(reports_dir.glob('POAM_*.xlsx'))) if reports_dir.exists() else 0
    summary_count = len(list(reports_dir.glob('summary_*.json'))) if reports_dir.exists() else 0
    baseline_count = len(list((reports_dir / 'baselines').glob('snapshot_*.json'))) if (reports_dir / 'baselines').exists() else 0
    
    print(f"Items to process:")
    print(f"  - {report_count} POAM reports")
    print(f"  - {summary_count} summary files")
    print(f"  - {baseline_count} baseline snapshots")
    print()
    
    if keep_baseline:
        print(f"📌 Will keep baseline: {keep_baseline.name}")
    if keep_latest_reports > 0:
        print(f"📌 Will keep latest {keep_latest_reports} report(s)")
    print()
    
    confirm = input("⚠️  Proceed with reset? (yes/no): ")
    
    if confirm.lower() != 'yes':
        print("❌ Reset cancelled")
        return False
    
    print()
    print("🔄 Resetting data...")
    print()
    
    deleted_count = 0
    
    # Clear reports (optionally keep latest N)
    if reports_dir.exists():
        report_files = sorted(reports_dir.glob('POAM_*.xlsx'), reverse=True)
        summary_files = sorted(reports_dir.glob('summary_*.json'), reverse=True)
        
        # Delete old reports
        for i, file in enumerate(report_files):
            if i >= keep_latest_reports:
                file.unlink()
                print(f"  ✓ Deleted: {file.name}")
                deleted_count += 1
        
        # Delete old summaries
        for i, file in enumerate(summary_files):
            if i >= keep_latest_reports:
                file.unlink()
                print(f"  ✓ Deleted: {file.name}")
                deleted_count += 1
        
        # Clear baselines (optionally keep one)
        baselines_dir = reports_dir / 'baselines'
        if baselines_dir.exists():
            for file in baselines_dir.glob('snapshot_*.json'):
                if keep_baseline is None or file != keep_baseline:
                    file.unlink()
                    print(f"  ✓ Deleted: {file.name}")
                    deleted_count += 1
    
    # Clear job history
    jobs_file = Path('webapp/jobs.json')
    if jobs_file.exists():
        jobs_file.unlink()
        print(f"  ✓ Deleted: {jobs_file.name}")
        deleted_count += 1
    
    # Clear uploaded files
    uploads_dir = Path('webapp/uploads')
    if uploads_dir.exists():
        for file in uploads_dir.glob('*'):
            if file.is_file():
                file.unlink()
                print(f"  ✓ Deleted: {file.name}")
                deleted_count += 1
    
    # Create empty jobs file
    jobs_file.write_text('{}')
    
    print()
    print("="*70)
    print(f"✅ Reset complete! Deleted {deleted_count} items")
    print("="*70)
    print()
    print("📋 Next steps:")
    print("  1. Restart the web server if running")
    print("  2. Upload your CSV scans in order:")
    if keep_baseline:
        print(f"     - First scan will use baseline: {keep_baseline.name}")
    else:
        print("     - First scan will establish new baseline")
    print("     - Second scan will compare against first")
    print("  3. Review the comparison results")
    print()
    print(f"💾 Backup location: {backup_dir}")
    print()
    
    return True

def interactive_reset():
    """Interactive reset with user choices."""
    
    print("="*70)
    print("POA&M Tool - Interactive Reset")
    print("="*70)
    print()
    print("Choose reset option:")
    print()
    print("1. Complete reset - Delete everything, start fresh")
    print("2. Keep latest baseline - Delete reports but keep last baseline")
    print("3. Keep specific baseline - Choose which baseline to keep")
    print("4. Keep latest reports - Keep last N reports and their baseline")
    print("5. Cancel")
    print()
    
    choice = input("Enter choice (1-5): ").strip()
    
    if choice == '1':
        print("\n🔴 Complete Reset - All data will be deleted")
        return reset_to_baseline(keep_baseline=None, keep_latest_reports=0)
    
    elif choice == '2':
        baselines = list_available_baselines()
        if not baselines:
            print("\n❌ No baselines found")
            return False
        latest_baseline = baselines[0]
        print(f"\n🟡 Keeping latest baseline: {latest_baseline.name}")
        return reset_to_baseline(keep_baseline=latest_baseline, keep_latest_reports=0)
    
    elif choice == '3':
        baselines = list_available_baselines()
        if not baselines:
            print("\n❌ No baselines found")
            return False
        
        print("\nAvailable baselines:")
        for i, baseline in enumerate(baselines, 1):
            print(f"  {i}. {baseline.name}")
        print()
        
        try:
            idx = int(input("Select baseline number: ")) - 1
            if 0 <= idx < len(baselines):
                selected = baselines[idx]
                print(f"\n🟡 Keeping baseline: {selected.name}")
                return reset_to_baseline(keep_baseline=selected, keep_latest_reports=0)
            else:
                print("❌ Invalid selection")
                return False
        except ValueError:
            print("❌ Invalid input")
            return False
    
    elif choice == '4':
        try:
            n = int(input("\nHow many latest reports to keep? "))
            if n > 0:
                print(f"\n🟢 Keeping latest {n} report(s) and their baseline")
                # Find the baseline associated with the Nth report
                reports = sorted(Path('reports').glob('POAM_*.xlsx'), reverse=True)
                if n <= len(reports):
                    baselines = list_available_baselines()
                    keep_baseline = baselines[0] if baselines else None
                    return reset_to_baseline(keep_baseline=keep_baseline, keep_latest_reports=n)
                else:
                    print(f"❌ Only {len(reports)} reports available")
                    return False
            else:
                print("❌ Must keep at least 1 report")
                return False
        except ValueError:
            print("❌ Invalid number")
            return False
    
    else:
        print("\n❌ Reset cancelled")
        return False

if __name__ == '__main__':
    try:
        if len(sys.argv) > 1 and sys.argv[1] == '--full':
            # Quick full reset without prompts
            reset_to_baseline(keep_baseline=None, keep_latest_reports=0)
        else:
            interactive_reset()
    except KeyboardInterrupt:
        print("\n\n❌ Reset cancelled by user")
    except Exception as e:
        print(f"\n❌ Error during reset: {e}")
        import traceback
        traceback.print_exc()

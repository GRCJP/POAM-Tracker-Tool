#!/usr/bin/env python3
"""
Migration script: Convert from old grouping system to canonical keys
This will clear old baselines and regenerate with canonical keys
"""
import sys
from pathlib import Path
import shutil
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

def backup_old_baselines():
    """Backup old baselines before migration"""
    baselines_dir = Path("reports/baselines")
    if not baselines_dir.exists():
        print("No baselines directory found")
        return None
    
    old_baselines = list(baselines_dir.glob("*.json"))
    if not old_baselines:
        print("No old baselines to backup")
        return None
    
    # Create backup directory
    backup_dir = Path("reports/baselines_old_system")
    backup_dir.mkdir(exist_ok=True)
    
    print(f"\n📦 Backing up {len(old_baselines)} old baseline(s)...")
    for baseline in old_baselines:
        dest = backup_dir / baseline.name
        shutil.copy2(baseline, dest)
        print(f"  ✓ {baseline.name}")
    
    return backup_dir


def clear_old_baselines():
    """Clear old baselines"""
    baselines_dir = Path("reports/baselines")
    if not baselines_dir.exists():
        return
    
    old_baselines = list(baselines_dir.glob("*.json"))
    if not old_baselines:
        return
    
    print(f"\n🗑️  Clearing {len(old_baselines)} old baseline(s)...")
    for baseline in old_baselines:
        baseline.unlink()
        print(f"  ✓ Deleted {baseline.name}")


def main():
    print("=" * 70)
    print("MIGRATION: Old Grouping System → Canonical Key System")
    print("=" * 70)
    
    print("\nThis script will:")
    print("1. Backup existing baselines to reports/baselines_old_system/")
    print("2. Clear old baselines from reports/baselines/")
    print("3. Next scan will create new baseline with canonical keys")
    
    response = input("\nProceed with migration? (yes/no): ")
    if response.lower() not in ['yes', 'y']:
        print("❌ Migration cancelled")
        return
    
    # Step 1: Backup
    backup_dir = backup_old_baselines()
    if backup_dir:
        print(f"\n✅ Backup complete: {backup_dir}")
    
    # Step 2: Clear
    clear_old_baselines()
    print("\n✅ Old baselines cleared")
    
    # Summary
    print("\n" + "=" * 70)
    print("MIGRATION COMPLETE")
    print("=" * 70)
    print("\nNext steps:")
    print("1. Upload a new scan via web interface")
    print("2. System will create new baseline with canonical keys")
    print("3. Future scans will use stable canonical key matching")
    print("\nBenefits:")
    print("  ✓ Sequential POA&M numbering (001, 002, 003...)")
    print("  ✓ No more duplicates from version changes")
    print("  ✓ Reopen detection for closed vulnerabilities")
    print("  ✓ QA reports for data quality")
    print("\nOld baselines backed up to: reports/baselines_old_system/")
    print("(Can be deleted after verifying new system works)")


if __name__ == '__main__':
    main()

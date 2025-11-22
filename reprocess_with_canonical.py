#!/usr/bin/env python3
"""
Reprocess latest scan with canonical key system
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from core.original_processor import process_csv_to_poam_canonical

def main():
    # Find latest CSV
    uploads = list(Path('webapp/uploads').glob('*.csv'))
    if not uploads:
        print("❌ No CSV files found in webapp/uploads/")
        return
    
    latest_csv = max(uploads, key=lambda p: p.stat().st_mtime)
    print(f"📄 Processing: {latest_csv.name}")
    
    # Clear old baseline first
    baselines_dir = Path("reports/baselines")
    if baselines_dir.exists():
        old_baselines = list(baselines_dir.glob("*.json"))
        if old_baselines:
            print(f"\n🗑️  Clearing {len(old_baselines)} old baseline(s)...")
            for baseline in old_baselines:
                baseline.unlink()
                print(f"  ✓ Deleted {baseline.name}")
    
    # Process with canonical keys
    print("\n🔄 Processing with canonical key system...")
    print("=" * 70)
    
    try:
        report_path = process_csv_to_poam_canonical(
            csv_path=latest_csv,
            output_dir=Path("reports"),
            baseline_mode="none",  # No baseline - fresh start
            save_snapshot_after=True
        )
        
        print("\n" + "=" * 70)
        print("✅ PROCESSING COMPLETE!")
        print("=" * 70)
        print(f"\n📊 Excel Report: {report_path}")
        print(f"📋 QA Outputs: reports/")
        print(f"\nGenerated files:")
        
        # List QA outputs
        for pattern in ['poam_candidates_*.csv', 'poam_actions_*.csv', 'qa_report_*.csv']:
            files = list(Path('reports').glob(pattern))
            if files:
                latest = max(files, key=lambda p: p.stat().st_mtime)
                print(f"  - {latest.name}")
        
        # Show POA&M count
        import pandas as pd
        df = pd.read_excel(report_path, sheet_name='POA&M')
        print(f"\n📈 Total POA&Ms: {len(df)}")
        print(f"   (Should be close to 74 unique vulnerabilities)")
        
        # Show first few IDs
        print(f"\n🔢 First 10 Finding IDs:")
        for i, fid in enumerate(df['Finding Identifier'].head(10), 1):
            print(f"   {i}. {fid}")
        
        print(f"\n✅ Numbering should now be sequential: FECCI-001, 002, 003...")
        
    except Exception as e:
        print(f"\n❌ Processing failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    main()

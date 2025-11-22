#!/usr/bin/env python3
"""
Check POA&M ID sequence and baseline status
"""
import json
from pathlib import Path
import pandas as pd

print("=" * 70)
print("POA&M ID SEQUENCE DIAGNOSTIC")
print("=" * 70)

# Check baselines
print("\n📁 BASELINES:")
baselines_dir = Path("reports/baselines")
if baselines_dir.exists():
    baselines = sorted(baselines_dir.glob("snapshot_*.json"), reverse=True)
    if baselines:
        latest = baselines[0]
        print(f"  Latest: {latest.name}")
        
        data = json.loads(latest.read_text())
        ids = [v.get('poam_id') for v in data.values() if v.get('poam_id')]
        
        if ids:
            nums = []
            for id in ids:
                parts = id.split('-')
                if len(parts) == 3 and parts[1].isdigit():
                    nums.append(int(parts[1]))
            
            if nums:
                print(f"  POA&M IDs in baseline: {len(ids)}")
                print(f"  Lowest ID: FECCI-{min(nums):03d}-2025")
                print(f"  Highest ID: FECCI-{max(nums):03d}-2025")
                print(f"  Next new POA&M will be: FECCI-{max(nums)+1:03d}-2025")
        else:
            print(f"  ⚠️  Baseline has no POA&M IDs")
    else:
        print("  ⚠️  No baselines found")
        print("  Next new POA&M will be: FECCI-001-2025")
else:
    print("  ⚠️  Baselines directory doesn't exist")
    print("  Next new POA&M will be: FECCI-001-2025")

# Check auto-save
print("\n📊 AUTO-SAVE POA&M:")
auto_save = Path("reports/auto_save_poam.xlsx")
if auto_save.exists():
    df = pd.read_excel(auto_save, sheet_name='POA&M')
    ids = df['Finding Identifier'].tolist()
    
    nums = []
    for id in ids:
        parts = str(id).split('-')
        if len(parts) == 3 and parts[1].isdigit():
            nums.append(int(parts[1]))
    
    if nums:
        print(f"  Total POA&Ms: {len(ids)}")
        print(f"  Lowest ID: FECCI-{min(nums):03d}-2025")
        print(f"  Highest ID: FECCI-{max(nums):03d}-2025")
        
        # Check for gaps
        all_nums = set(range(min(nums), max(nums) + 1))
        existing_nums = set(nums)
        gaps = sorted(all_nums - existing_nums)
        
        if gaps:
            print(f"  ⚠️  GAPS in sequence: {len(gaps)} missing IDs")
            if len(gaps) <= 10:
                print(f"     Missing: {[f'FECCI-{n:03d}-2025' for n in gaps]}")
            else:
                print(f"     First 5 missing: {[f'FECCI-{n:03d}-2025' for n in gaps[:5]]}")
        else:
            print(f"  ✅ No gaps in sequence")
else:
    print("  ⚠️  No auto-save file found")

# Check latest reports
print("\n📄 LATEST REPORTS:")
reports_dir = Path("reports")
excels = sorted(reports_dir.glob("POAM_*.xlsx"), key=lambda p: p.stat().st_mtime, reverse=True)
if excels:
    for excel in excels[:3]:
        df = pd.read_excel(excel, sheet_name='POA&M')
        ids = df['Finding Identifier'].tolist()
        
        nums = []
        for id in ids:
            parts = str(id).split('-')
            if len(parts) == 3 and parts[1].isdigit():
                nums.append(int(parts[1]))
        
        if nums:
            print(f"  {excel.name}: {len(ids)} POA&Ms, IDs {min(nums):03d}-{max(nums):03d}")
else:
    print("  ⚠️  No POAM_*.xlsx files found")

print("\n" + "=" * 70)
print("SUMMARY")
print("=" * 70)
print("\nThe POA&M ID sequence works like this:")
print("1. System checks baseline for highest ID number")
print("2. New POA&Ms get next sequential number")
print("3. Closed POA&Ms stay in baseline (preserve history)")
print("4. IDs never get reused")
print("\nIf you want to start fresh from FECCI-001-2025:")
print("  rm -rf reports/baselines/*.json")
print("  python3 reprocess_with_canonical.py")

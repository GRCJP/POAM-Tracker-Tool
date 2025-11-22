#!/usr/bin/env python3
"""
Test script for canonical key system
Run this to validate the implementation
"""
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from core.original_processor import process_csv_to_poam_canonical
from core.canon import (
    normalize_product, extract_primary_ids, extract_required_version,
    make_canonical_key, templated_title
)

def test_canon_functions():
    """Test canonical key generation functions"""
    print("=" * 60)
    print("Testing Canonical Key Functions")
    print("=" * 60)
    
    # Test 1: Product normalization
    print("\n1. Product Normalization:")
    test_cases = [
        "Google Chrome 120.0.1 Multiple Vulnerabilities",
        "Apache HTTP Server 2.4.50 Security Update",
        "Microsoft Windows 10 Patch",
    ]
    for test in test_cases:
        result = normalize_product(test)
        print(f"  {test[:50]:50} → {result}")
    
    # Test 2: CVE extraction
    print("\n2. Primary ID Extraction:")
    test_cases = [
        ("Chrome Multiple Vulnerabilities", "CVE-2024-12345 and CVE-2024-12346"),
        ("Apache Security Update", "QID: 38643"),
        ("Windows Patch", "Plugin ID: 12345"),
    ]
    for title, desc in test_cases:
        ids = extract_primary_ids(title, desc)
        print(f"  {title:30} + {desc:30} → {ids}")
    
    # Test 3: Version extraction
    print("\n3. Version Extraction:")
    test_cases = [
        "Affects Chrome 120.0.1 through 120.0.5",
        "Apache 2.4.50 vulnerability",
        "Windows 10 version 19045",
    ]
    for test in test_cases:
        version = extract_required_version(test)
        print(f"  {test:50} → {version}")
    
    # Test 4: Canonical key generation
    print("\n4. Canonical Key Generation:")
    test_cases = [
        ("Chrome", ["CVE-2024-12345"], "120.0"),
        ("Apache", ["CVE-2024-5678"], "2.4"),
        ("Windows", ["CVE-2024-9999"], "10.0"),
    ]
    for product, ids, version in test_cases:
        key = make_canonical_key(product, ids, version)
        title = templated_title(product, ids, version)
        print(f"  Product: {product}, IDs: {ids}, Version: {version}")
        print(f"    Key:   {key}")
        print(f"    Title: {title}")
    
    print("\n✅ Canonical function tests complete!")


def test_csv_processing():
    """Test CSV processing with canonical keys"""
    print("\n" + "=" * 60)
    print("Testing CSV Processing")
    print("=" * 60)
    
    # Find test CSV
    test_csv = Path("test_simple.csv")
    if not test_csv.exists():
        print(f"⚠️  Test CSV not found: {test_csv}")
        print("Skipping CSV processing test")
        return
    
    print(f"\nProcessing: {test_csv}")
    
    # Set up output directory
    output_dir = Path("reports")
    output_dir.mkdir(exist_ok=True)
    
    try:
        # Process with canonical keys
        report_path = process_csv_to_poam_canonical(
            csv_path=test_csv,
            output_dir=output_dir,
            baseline_mode="latest",
            save_snapshot_after=True
        )
        
        print(f"\n✅ Processing complete!")
        print(f"📊 Report: {report_path}")
        print(f"📋 Check QA outputs in: {output_dir}")
        
        # List generated files
        print("\nGenerated files:")
        for pattern in ['poam_candidates_*.csv', 'poam_actions_*.csv', 'qa_report_*.csv']:
            files = list(output_dir.glob(pattern))
            if files:
                latest = max(files, key=lambda p: p.stat().st_mtime)
                print(f"  - {latest.name}")
        
    except Exception as e:
        print(f"\n❌ Processing failed: {e}")
        import traceback
        traceback.print_exc()


def main():
    """Run all tests"""
    print("\n" + "=" * 60)
    print("CANONICAL KEY SYSTEM TEST SUITE")
    print("=" * 60)
    
    # Test 1: Core functions
    test_canon_functions()
    
    # Test 2: CSV processing
    test_csv_processing()
    
    print("\n" + "=" * 60)
    print("TEST SUITE COMPLETE")
    print("=" * 60)
    print("\nNext steps:")
    print("1. Review qa_report.csv for any issues")
    print("2. Check poam_candidates.csv for grouping accuracy")
    print("3. Review poam_actions.csv for baseline changes")
    print("4. If no BLOCKER issues, baseline was saved automatically")


if __name__ == '__main__':
    main()

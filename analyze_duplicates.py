#!/usr/bin/env python3
"""Detailed analysis of duplicate groupings in POAM report."""

import pandas as pd
from collections import defaultdict
import re

# Load the report
df = pd.read_excel('/Users/jleepe/repo/POAM Tool/POAM_20251104_084102.xlsx', sheet_name='POA&M')

print("="*80)
print("POAM GROUPING DUPLICATE ANALYSIS")
print("="*80)
print(f"\nTotal POA&M Entries: {len(df)}\n")

# Extract base application names
def get_base_app(vuln_name):
    """Extract base application name, removing OS prefix and specific details."""
    # Remove OS prefix
    name = re.sub(r'^(Windows|Linux|MacOS|Unix|Other)_', '', vuln_name)
    # Remove common suffixes
    name = re.sub(r'_(Multiple_Vulnerabilities?|Security_Updates?|Application|Server|Browser|Suite|Product|Driver|Client|Desktop|Workplace|Apps?)$', '', name)
    # Remove specific vulnerability types
    name = re.sub(r'_(Remote_Code_Execution|Heap_Buffer_Overflow|Arbitrary_Code_Execution|Improper_.*|Parsing).*$', '', name)
    return name

# Group by base application
app_groups = defaultdict(list)
for idx, row in df.iterrows():
    vuln_name = row['Vulnerability Name']
    base_app = get_base_app(vuln_name)
    app_groups[base_app].append(vuln_name)

# Find duplicates (apps with multiple entries)
duplicates = {app: entries for app, entries in app_groups.items() if len(entries) > 1}

print(f"Applications with Multiple Entries: {len(duplicates)}\n")
print("="*80)

# Sort by number of duplicates
sorted_duplicates = sorted(duplicates.items(), key=lambda x: len(x[1]), reverse=True)

total_consolidation = 0
for app, entries in sorted_duplicates:
    count = len(entries)
    savings = count - 1
    total_consolidation += savings
    
    print(f"\n🔴 {app}")
    print(f"   Current: {count} entries | Potential: 1 entry | Savings: {savings}")
    print(f"   Entries:")
    for entry in sorted(entries):
        print(f"      - {entry}")

print("\n" + "="*80)
print(f"\n📊 CONSOLIDATION SUMMARY:")
print(f"   Current Total Entries: {len(df)}")
print(f"   Applications with Duplicates: {len(duplicates)}")
print(f"   Potential Entries After Consolidation: {len(df) - total_consolidation}")
print(f"   Total Reduction: {total_consolidation} entries ({total_consolidation/len(df)*100:.1f}%)")
print("\n" + "="*80)

# Show top consolidation opportunities
print("\n🎯 TOP CONSOLIDATION OPPORTUNITIES:\n")
top_10 = sorted_duplicates[:10]
for i, (app, entries) in enumerate(top_10, 1):
    savings = len(entries) - 1
    print(f"   {i:2d}. {app:40s} - {len(entries)} entries → 1 entry (save {savings})")

print("\n" + "="*80)

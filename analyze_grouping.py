#!/usr/bin/env python3
"""Analyze POAM grouping to identify duplicate patterns."""

import pandas as pd
from collections import Counter
import re

# Load the report
df = pd.read_excel('/Users/jleepe/repo/POAM Tool/POAM_20251104_084102.xlsx', sheet_name='POA&M')

print(f"Total POA&M entries: {len(df)}\n")
print("="*80)

# Get all vulnerability names
vuln_names = df['Vulnerability Name'].tolist()

# Look for patterns that suggest duplicates
print("\n🔍 ANALYZING GROUPING PATTERNS:\n")

# Extract base application names (remove OS prefix and specific vulnerability details)
def extract_app_name(name):
    """Extract the core application name from vulnerability name."""
    # Remove OS prefix
    name = re.sub(r'^(Windows|Linux|MacOS|Unix)_', '', name)
    # Remove common suffixes
    name = re.sub(r'_(Multiple_Vulnerabilities?|Security_Updates?|Application|Server|Browser|Suite|Product|Driver).*$', '', name)
    return name

app_counter = Counter()
for name in vuln_names:
    app_name = extract_app_name(name)
    app_counter[app_name] += 1

print("📊 Applications appearing multiple times:\n")
duplicates = [(app, count) for app, count in app_counter.items() if count > 1]
duplicates.sort(key=lambda x: x[1], reverse=True)

for app, count in duplicates:
    print(f"  {app:50s} : {count} entries")
    # Show the actual entries
    matching = [v for v in vuln_names if extract_app_name(v) == app]
    for m in matching:
        print(f"    - {m}")
    print()

print("\n" + "="*80)
print(f"\n📈 SUMMARY:")
print(f"  Total unique entries: {len(vuln_names)}")
print(f"  Apps with duplicates: {len(duplicates)}")
print(f"  Potential consolidation: {sum(count - 1 for _, count in duplicates)} entries could be merged")

#!/usr/bin/env python3
"""Analyze vulnerability patterns to determine smart sub-categorization."""

import pandas as pd
from collections import defaultdict
import re

# Load both sheets
poam_df = pd.read_excel('/Users/jleepe/repo/POAM Tool/POAM_20251104_084102.xlsx', sheet_name='POA&M')
asset_df = pd.read_excel('/Users/jleepe/repo/POAM Tool/POAM_20251104_084102.xlsx', sheet_name='Asset Detail')

print("="*100)
print("INTELLIGENT GROUPING ANALYSIS - Sub-Category Detection")
print("="*100)

# Analyze specific applications to understand sub-category needs
apps_to_analyze = {
    'Apache': ['apache'],
    'Oracle': ['oracle'],
    'Java': ['java'],
    'Python': ['python'],
    'Microsoft': ['microsoft'],
    'Adobe': ['adobe'],
    'Zoom': ['zoom'],
    'Git': ['git'],
}

for app_name, keywords in apps_to_analyze.items():
    print(f"\n{'='*100}")
    print(f"🔍 {app_name.upper()} - Sub-Category Analysis")
    print(f"{'='*100}")
    
    # Find all POAMs related to this app
    related_poams = []
    for idx, row in poam_df.iterrows():
        vuln_name = row['Vulnerability Name']
        if any(kw in vuln_name.lower() for kw in keywords):
            related_poams.append({
                'name': vuln_name,
                'finding_id': row['Finding Identifier'],
                'description': row['Finding Description'][:200] if pd.notna(row['Finding Description']) else ''
            })
    
    if not related_poams:
        print(f"   No entries found")
        continue
    
    print(f"\n   Current POAMs: {len(related_poams)}")
    print(f"   Entries:")
    for p in related_poams:
        print(f"      • {p['name']}")
        # Show first line of description to understand the finding
        if p['description']:
            desc_line = p['description'].split('\n')[0][:150]
            print(f"        → {desc_line}...")
    
    # Analyze asset detail to see actual vulnerability titles
    print(f"\n   Sample Vulnerability Titles from Asset Detail:")
    asset_matches = asset_df[asset_df['Vulnerability Title'].str.contains('|'.join(keywords), case=False, na=False)]
    unique_titles = asset_matches['Vulnerability Title'].unique()[:10]  # Show first 10
    for title in unique_titles:
        print(f"      • {title}")
    
    # Suggest grouping
    print(f"\n   💡 Suggested Grouping Strategy:")
    if app_name == 'Apache':
        print(f"      → Apache Tomcat Server (separate)")
        print(f"      → Apache HTTP/Web Server (separate)")
        print(f"      → Apache Commons/Libraries (combined)")
    elif app_name == 'Oracle':
        print(f"      → Oracle Database (separate)")
        print(f"      → Oracle Java SE (separate)")
        print(f"      → Oracle Java Runtime/JRE (separate)")
        print(f"      → Oracle Virtualization (separate)")
    elif app_name == 'Java':
        print(f"      → Java Runtime Environment (JRE) - combined")
        print(f"      → Java Development Kit (JDK) - if present, separate")
    elif app_name == 'Python':
        print(f"      → Python Runtime (combined)")
        print(f"      → Python Extensions (VS Code, etc.) - separate if significant")
    elif app_name == 'Microsoft':
        print(f"      → Already well-categorized (Office, Teams, SQL Server, etc.)")
    else:
        print(f"      → Single consolidated POAM")

print("\n" + "="*100)
print("\n📋 GROUPING RULES RECOMMENDATION:")
print("="*100)
print("""
1. **Application-Level Grouping** (Primary)
   - Group by main application (Apache, Oracle, Java, etc.)
   - Remove OS prefix (Windows/Linux/Other)
   
2. **Product-Line Sub-Categories** (Secondary)
   - Apache: Tomcat | HTTP Server | Commons/Libraries
   - Oracle: Database | Java SE | Java Runtime | Virtualization
   - Microsoft: Already split (Office, Teams, SQL Server, etc.)
   
3. **Consolidation Rules**:
   - Same app + same product line = 1 POAM
   - Different product lines = separate POAMs
   - Vulnerability-specific suffixes removed (RCE, Buffer Overflow, etc.)
   
4. **OS Handling**:
   - OS shown in "Operating System" column
   - OS-specific POAMs only for actual OS patches (Windows Updates, Linux Kernel)
   
5. **Asset Detail Sheet**:
   - Shows ALL individual vulnerabilities for each POAM
   - Includes specific CVEs, QIDs, affected assets
   - Maintains full audit trail
""")

print("\n" + "="*100)

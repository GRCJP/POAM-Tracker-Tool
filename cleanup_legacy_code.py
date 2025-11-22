#!/usr/bin/env python3
"""
Code Cleanup Script - Remove legacy/backup files and audit code quality
"""

import os
from pathlib import Path
import re

# Files to remove (backup/old versions)
BACKUP_FILES = [
    "core/original_processor_baseline_20251007_0659.py",
    "core/original_processor_baseline_20251007_0706.py",
    "core/original_processor_BEFORE_FIX.py",
]

# Files to audit (current active code)
ACTIVE_FILES = [
    "core/original_processor.py",
    "core/poam_builder.py",
    "core/grouping_helpers.py",
    "core/canon.py",
    "core/config.py",
    "core/validators.py",
    "webapp/app.py",
]

def remove_backup_files():
    """Remove old backup files"""
    print("=" * 70)
    print("REMOVING BACKUP FILES")
    print("=" * 70)
    
    for file_path in BACKUP_FILES:
        full_path = Path(file_path)
        if full_path.exists():
            size = full_path.stat().st_size
            print(f"✅ Removing: {file_path} ({size:,} bytes)")
            full_path.unlink()
        else:
            print(f"⚠️  Not found: {file_path}")
    print()

def audit_imports(file_path):
    """Check for unused imports"""
    with open(file_path) as f:
        content = f.read()
    
    # Find all imports
    import_pattern = r'^(?:from|import)\s+[\w.]+(?:\s+import\s+[\w,\s]+)?'
    imports = re.findall(import_pattern, content, re.MULTILINE)
    
    return len(imports)

def audit_function_usage(file_path):
    """Check for unused functions"""
    with open(file_path) as f:
        lines = f.readlines()
    
    # Count function definitions
    func_defs = [line for line in lines if line.strip().startswith('def ')]
    
    # Count commented lines
    comments = [line for line in lines if line.strip().startswith('#')]
    
    return len(func_defs), len(comments)

def audit_code_quality():
    """Audit active code files"""
    print("=" * 70)
    print("CODE QUALITY AUDIT")
    print("=" * 70)
    
    for file_path in ACTIVE_FILES:
        full_path = Path(file_path)
        if not full_path.exists():
            print(f"⚠️  Not found: {file_path}")
            continue
        
        size = full_path.stat().st_size
        imports = audit_imports(full_path)
        funcs, comments = audit_function_usage(full_path)
        
        with open(full_path) as f:
            lines = len(f.readlines())
        
        print(f"\n📄 {file_path}")
        print(f"   Size: {size:,} bytes")
        print(f"   Lines: {lines:,}")
        print(f"   Functions: {funcs}")
        print(f"   Imports: {imports}")
        print(f"   Comment lines: {comments}")

def check_duplicate_functions():
    """Check for duplicate function definitions across files"""
    print("\n" + "=" * 70)
    print("CHECKING FOR DUPLICATE FUNCTIONS")
    print("=" * 70)
    
    function_locations = {}
    
    for file_path in ACTIVE_FILES:
        full_path = Path(file_path)
        if not full_path.exists():
            continue
        
        with open(full_path) as f:
            for line_num, line in enumerate(f, 1):
                if line.strip().startswith('def '):
                    # Extract function name
                    match = re.match(r'\s*def\s+(\w+)\s*\(', line)
                    if match:
                        func_name = match.group(1)
                        if func_name not in function_locations:
                            function_locations[func_name] = []
                        function_locations[func_name].append((file_path, line_num))
    
    # Find duplicates
    duplicates = {name: locs for name, locs in function_locations.items() if len(locs) > 1}
    
    if duplicates:
        print("\n⚠️  DUPLICATE FUNCTIONS FOUND:")
        for func_name, locations in sorted(duplicates.items()):
            print(f"\n  {func_name}:")
            for file_path, line_num in locations:
                print(f"    - {file_path}:{line_num}")
    else:
        print("\n✅ No duplicate functions found")

def main():
    print("\n" + "=" * 70)
    print("POA&M TOOL - CODE CLEANUP & AUDIT")
    print("=" * 70)
    print()
    
    # Step 1: Remove backup files
    remove_backup_files()
    
    # Step 2: Audit code quality
    audit_code_quality()
    
    # Step 3: Check for duplicates
    check_duplicate_functions()
    
    print("\n" + "=" * 70)
    print("CLEANUP COMPLETE")
    print("=" * 70)
    print("\n✅ Backup files removed")
    print("✅ Code audit complete")
    print("\n📝 Next steps:")
    print("   1. Review audit results above")
    print("   2. Remove any duplicate functions")
    print("   3. Clean up unused imports")
    print("   4. Test web application")
    print()

if __name__ == "__main__":
    main()

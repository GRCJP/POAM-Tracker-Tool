#!/bin/bash
# Start completely fresh with canonical key system

echo "=========================================="
echo "START FRESH - CANONICAL KEY SYSTEM"
echo "=========================================="
echo ""
echo "This will:"
echo "1. Archive old auto_save_poam.xlsx"
echo "2. Clear all baselines"
echo "3. Next scan will start at FECCI-001-2025"
echo ""
read -p "Continue? (yes/no): " confirm

if [ "$confirm" != "yes" ]; then
    echo "❌ Cancelled"
    exit 1
fi

echo ""
echo "📦 Archiving old data..."
mkdir -p reports/archive_old_system

# Archive auto-save
if [ -f "reports/auto_save_poam.xlsx" ]; then
    mv reports/auto_save_poam.xlsx "reports/archive_old_system/auto_save_poam_$(date +%Y%m%d_%H%M%S).xlsx"
    echo "✅ Archived auto_save_poam.xlsx"
fi

# Archive baselines
if [ -d "reports/baselines" ] && [ "$(ls -A reports/baselines)" ]; then
    mkdir -p "reports/archive_old_system/baselines_$(date +%Y%m%d_%H%M%S)"
    mv reports/baselines/*.json "reports/archive_old_system/baselines_$(date +%Y%m%d_%H%M%S)/" 2>/dev/null || true
    echo "✅ Archived baselines"
fi

echo ""
echo "=========================================="
echo "✅ READY FOR FRESH START!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Start web server: ./launch_poam.sh"
echo "2. Upload a scan CSV"
echo "3. POA&M IDs will start at FECCI-001-2025"
echo "4. Future scans will continue sequentially"
echo ""
echo "Old data archived to: reports/archive_old_system/"

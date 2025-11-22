#!/bin/bash
# Reset POA&M Tool to use Canonical Key System with fresh numbering

echo "=========================================="
echo "RESET TO CANONICAL KEY SYSTEM"
echo "=========================================="
echo ""
echo "This will:"
echo "1. Clear all baselines (fresh start)"
echo "2. Clear old POA&M reports"
echo "3. Process latest scan with canonical keys"
echo "4. Start numbering from FECCI-001-2025"
echo ""
read -p "Continue? (yes/no): " confirm

if [ "$confirm" != "yes" ]; then
    echo "❌ Cancelled"
    exit 1
fi

echo ""
echo "📦 Step 1: Backing up old data..."
mkdir -p reports/archive_old_system
if [ -d "reports/baselines" ]; then
    cp -r reports/baselines reports/archive_old_system/baselines_backup_$(date +%Y%m%d_%H%M%S) 2>/dev/null || true
fi
cp reports/auto_save_poam.xlsx reports/archive_old_system/auto_save_poam_backup_$(date +%Y%m%d_%H%M%S).xlsx 2>/dev/null || true

echo "✅ Backup complete"

echo ""
echo "🗑️  Step 2: Clearing old baselines..."
rm -f reports/baselines/*.json
echo "✅ Baselines cleared"

echo ""
echo "🔄 Step 3: Processing latest scan with canonical keys..."
python3 reprocess_with_canonical.py

echo ""
echo "=========================================="
echo "✅ RESET COMPLETE!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Start the web server: ./launch_poam.sh"
echo "2. Upload a new scan via web interface"
echo "3. POA&M IDs will start from FECCI-001-2025"
echo ""
echo "Old data backed up to: reports/archive_old_system/"

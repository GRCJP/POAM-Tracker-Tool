#!/bin/bash
# POA&M Tool - Quick Reset Script

cd "$(dirname "$0")"

echo ""
echo "╔════════════════════════════════════════════════════════════════╗"
echo "║         POA&M Tool - Data Reset Utility                       ║"
echo "╚════════════════════════════════════════════════════════════════╝"
echo ""

python3 reset_data.py "$@"

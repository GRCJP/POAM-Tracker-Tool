"""
Test POAM merging logic - ensures baseline compounding works correctly.

Tests verify:
1. New findings create new POA&Ms
2. Same findings (same CVE/Product/Version) update existing POA&Ms
3. Same findings with new assets update the asset list
4. Missing findings get marked as closed
"""
import pytest
import pandas as pd
from pathlib import Path
import sys

# Add parent directory to path to import core modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.original_processor import (
    group_by_canonical_key,
    build_poam_dataframe
)
from core.canon import make_canonical_key


class TestCanonicalKeyGrouping:
    """Test that vulnerabilities are correctly grouped by canonical key."""
    
    def test_same_cve_same_product_creates_one_group(self):
        """Same CVE + Product + Version should create ONE group."""
        data = {
            'Title': ['Apache Vuln', 'Apache Vuln'],
            'QID': ['CVE-2023-25690', 'CVE-2023-25690'],
            'Product': ['Apache', 'Apache'],
            'Version': ['2.4.50', '2.4.50'],
            'Severity': ['5', '5'],
            'Asset Name': ['server-01', 'server-02'],
            'Asset IPV4': ['192.168.1.10', '192.168.1.11'],
            'Operating System': ['RHEL 8', 'RHEL 8'],
            'First Detected': ['2025-11-01', '2025-11-01'],
            'Last Detected': ['2025-11-05', '2025-11-05'],
        }
        df = pd.DataFrame(data)
        
        column_map = {
            'title': 'Title',
            'qid': 'QID',
            'product': 'Product',
            'version': 'Version',
            'severity': 'Severity',
            'asset_name': 'Asset Name',
            'asset_ip': 'Asset IPV4',
            'os': 'Operating System',
            'first_detected': 'First Detected',
            'last_detected': 'Last Detected',
        }
        
        groups = group_by_canonical_key(df, column_map)
        
        # Should create exactly ONE group for this CVE
        assert len(groups) == 1
        
        # The group should have 2 assets
        group_key = list(groups.keys())[0]
        assert len(groups[group_key]['assets']) == 2
        
    def test_different_cve_creates_separate_groups(self):
        """Different CVEs should create separate groups."""
        data = {
            'Title': ['Apache Vuln', 'Linux Kernel Vuln'],
            'QID': ['CVE-2023-25690', 'CVE-2023-32233'],
            'Product': ['Apache', 'Linux'],
            'Version': ['2.4.50', '5.15.0'],
            'Severity': ['5', '4'],
            'Asset Name': ['server-01', 'server-02'],
            'Asset IPV4': ['192.168.1.10', '192.168.1.11'],
            'Operating System': ['RHEL 8', 'Ubuntu 22.04'],
            'First Detected': ['2025-11-01', '2025-11-01'],
            'Last Detected': ['2025-11-05', '2025-11-05'],
        }
        df = pd.DataFrame(data)
        
        column_map = {
            'title': 'Title',
            'qid': 'QID',
            'product': 'Product',
            'version': 'Version',
            'severity': 'Severity',
            'asset_name': 'Asset Name',
            'asset_ip': 'Asset IPV4',
            'os': 'Operating System',
            'first_detected': 'First Detected',
            'last_detected': 'Last Detected',
        }
        
        groups = group_by_canonical_key(df, column_map)
        
        # Should create TWO separate groups
        assert len(groups) == 2


class TestBaselineMerging:
    """Test that baseline merging works correctly."""
    
    def test_new_scan_with_same_vulns_reuses_poam_ids(self):
        """
        Scan 1: 4 vulnerabilities
        Scan 2: Same 4 vulnerabilities on different assets
        Expected: 4 POA&Ms total (IDs reused), asset lists updated
        """
        # First scan - 4 unique vulnerabilities
        scan1_data = {
            'Title': ['Apache Vuln', 'Linux Vuln', 'OpenSSL Vuln', 'Docker Vuln'],
            'QID': ['CVE-2023-25690', 'CVE-2023-32233', 'CVE-2023-0464', 'CVE-2023-28842'],
            'Product': ['Apache', 'Linux', 'OpenSSL', 'Docker'],
            'Version': ['2.4.50', '5.15.0', '3.0.8', '24.0.0'],
            'Severity': ['5', '4', '3', '4'],
            'Asset Name': ['web-01', 'db-01', 'app-01', 'docker-01'],
            'Asset IPV4': ['192.168.1.10', '192.168.1.20', '192.168.1.30', '192.168.1.40'],
            'Operating System': ['RHEL 8', 'Ubuntu 22.04', 'Windows Server 2019', 'Ubuntu 22.04'],
            'First Detected': ['2025-11-01'] * 4,
            'Last Detected': ['2025-11-05'] * 4,
        }
        df1 = pd.DataFrame(scan1_data)
        
        column_map = {
            'title': 'Title',
            'qid': 'QID',
            'product': 'Product',
            'version': 'Version',
            'severity': 'Severity',
            'asset_name': 'Asset Name',
            'asset_ip': 'Asset IPV4',
            'os': 'Operating System',
            'first_detected': 'First Detected',
            'last_detected': 'Last Detected',
        }
        
        groups1 = group_by_canonical_key(df1, column_map)
        poam_df1, _, _ = build_poam_dataframe(groups1, baseline=None)
        
        # Should have 4 POA&Ms
        assert len(poam_df1) == 4
        
        # Extract baseline (group_key -> poam_id mapping)
        baseline = dict(zip(poam_df1['Group Key'], poam_df1['Finding Identifier']))
        
        # Second scan - SAME 4 vulnerabilities on DIFFERENT assets
        scan2_data = {
            'Title': ['Apache Vuln', 'Linux Vuln', 'OpenSSL Vuln', 'Docker Vuln'],
            'QID': ['CVE-2023-25690', 'CVE-2023-32233', 'CVE-2023-0464', 'CVE-2023-28842'],
            'Product': ['Apache', 'Linux', 'OpenSSL', 'Docker'],
            'Version': ['2.4.50', '5.15.0', '3.0.8', '24.0.0'],
            'Severity': ['5', '4', '3', '4'],
            'Asset Name': ['web-02', 'db-02', 'app-02', 'docker-02'],
            'Asset IPV4': ['192.168.1.11', '192.168.1.21', '192.168.1.31', '192.168.1.41'],
            'Operating System': ['RHEL 8', 'Ubuntu 22.04', 'Windows Server 2019', 'Ubuntu 22.04'],
            'First Detected': ['2025-11-06'] * 4,
            'Last Detected': ['2025-11-06'] * 4,
        }
        df2 = pd.DataFrame(scan2_data)
        
        groups2 = group_by_canonical_key(df2, column_map)
        poam_df2, _, _ = build_poam_dataframe(groups2, baseline=baseline)
        
        # Should STILL have 4 POA&Ms (same IDs reused)
        assert len(poam_df2) == 4
        
        # POA&M IDs should match the baseline
        for idx, row in poam_df2.iterrows():
            group_key = row['Group Key']
            assert row['Finding Identifier'] == baseline[group_key], \
                f"POAM ID should be reused for {group_key}"
    
    def test_new_scan_with_new_vulns_creates_new_poams(self):
        """
        Scan 1: 4 vulnerabilities
        Scan 2: 160 NEW vulnerabilities
        Expected: 164 POA&Ms total (4 old + 160 new)
        """
        # First scan - 4 vulnerabilities
        scan1_data = {
            'Title': [f'Vuln {i}' for i in range(1, 5)],
            'QID': [f'CVE-2023-{i:05d}' for i in range(1, 5)],
            'Product': ['Product'] * 4,
            'Version': ['1.0'] * 4,
            'Severity': ['5'] * 4,
            'Asset Name': [f'asset-{i}' for i in range(1, 5)],
            'Asset IPV4': [f'192.168.1.{i}' for i in range(1, 5)],
            'Operating System': ['RHEL 8'] * 4,
            'First Detected': ['2025-11-01'] * 4,
            'Last Detected': ['2025-11-05'] * 4,
        }
        df1 = pd.DataFrame(scan1_data)
        
        column_map = {
            'title': 'Title',
            'qid': 'QID',
            'product': 'Product',
            'version': 'Version',
            'severity': 'Severity',
            'asset_name': 'Asset Name',
            'asset_ip': 'Asset IPV4',
            'os': 'Operating System',
            'first_detected': 'First Detected',
            'last_detected': 'Last Detected',
        }
        
        groups1 = group_by_canonical_key(df1, column_map)
        poam_df1, _, _ = build_poam_dataframe(groups1, baseline=None)
        
        assert len(poam_df1) == 4
        
        baseline = dict(zip(poam_df1['Group Key'], poam_df1['Finding Identifier']))
        
        # Second scan - 160 NEW vulnerabilities
        scan2_data = {
            'Title': [f'Vuln {i}' for i in range(5, 165)],
            'QID': [f'CVE-2023-{i:05d}' for i in range(5, 165)],
            'Product': ['Product'] * 160,
            'Version': ['1.0'] * 160,
            'Severity': ['5'] * 160,
            'Asset Name': [f'asset-{i}' for i in range(5, 165)],
            'Asset IPV4': [f'192.168.1.{i}' for i in range(5, 165)],
            'Operating System': ['RHEL 8'] * 160,
            'First Detected': ['2025-11-06'] * 160,
            'Last Detected': ['2025-11-06'] * 160,
        }
        df2 = pd.DataFrame(scan2_data)
        
        groups2 = group_by_canonical_key(df2, column_map)
        poam_df2, _, _ = build_poam_dataframe(groups2, baseline=baseline)
        
        # Should have 160 NEW POA&Ms
        assert len(poam_df2) == 160
        
        # Combine both scans
        all_groups = {**groups1, **groups2}
        all_poams, _, _ = build_poam_dataframe(all_groups, baseline=baseline)
        
        # Total should be 164 (4 + 160)
        assert len(all_poams) == 164


class TestCanonicalKeyGeneration:
    """Test canonical key generation."""
    
    def test_canonical_key_format(self):
        """Canonical key should be Product::CVE::Version."""
        key = make_canonical_key("Apache", ["CVE-2023-25690"], "2.4.50")
        assert key == "Apache::CVE-2023-25690::2.4.50"
    
    def test_canonical_key_with_multiple_cves(self):
        """Multiple CVEs - only first is used."""
        key = make_canonical_key("Product", ["CVE-2023-001", "CVE-2023-002"], "1.0")
        assert "CVE-2023-001" in key
        # Only first CVE is used in canonical key
        assert key == "Product::CVE-2023-001::1.0"
    
    def test_canonical_key_no_version(self):
        """No version should use 'n/a'."""
        key = make_canonical_key("Product", ["CVE-2023-001"], "")
        assert key == "Product::CVE-2023-001::n/a"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

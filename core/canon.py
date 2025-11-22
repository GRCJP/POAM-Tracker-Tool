#!/usr/bin/env python3
"""
Canonical Key System - Core Functions
Provides stable vulnerability identification and version-aware grouping
"""
import re
from typing import Optional, List, Dict, Tuple

# Product normalization aliases
PRODUCT_ALIASES = {
    # Browsers
    "google chrome": "Chrome",
    "mozilla firefox": "Firefox",
    "microsoft edge": "Edge",
    "internet explorer": "IE",
    "safari": "Safari",
    
    # Web Servers
    "apache http server": "Apache",
    "apache httpd": "Apache",
    "nginx": "Nginx",
    "microsoft iis": "IIS",
    "internet information services": "IIS",
    
    # Operating Systems
    "microsoft windows": "Windows",
    "windows server": "Windows",
    "red hat enterprise linux": "RHEL",
    "ubuntu linux": "Ubuntu",
    "centos": "CentOS",
    "debian": "Debian",
    
    # Databases
    "mysql": "MySQL",
    "postgresql": "PostgreSQL",
    "microsoft sql server": "MSSQL",
    "oracle database": "Oracle",
    "mongodb": "MongoDB",
    
    # Languages/Runtimes
    "python": "Python",
    "node.js": "NodeJS",
    "java": "Java",
    ".net framework": "DotNet",
    "php": "PHP",
    
    # Common Software
    "adobe acrobat": "Acrobat",
    "adobe reader": "Acrobat",
    "microsoft office": "Office",
    "openssl": "OpenSSL",
    "openssh": "OpenSSH",
}

# CVE pattern
CVE_PATTERN = re.compile(r'CVE-\d{4}-\d{4,7}', re.IGNORECASE)

# QID pattern (Qualys)
QID_PATTERN = re.compile(r'QID[:\s-]?(\d+)', re.IGNORECASE)

# Plugin ID pattern (Nessus/Tenable)
PLUGIN_PATTERN = re.compile(r'Plugin[:\s-]?ID[:\s]?(\d+)', re.IGNORECASE)

# Version patterns
VERSION_PATTERN = re.compile(
    r'(?:version|ver\.?|v\.?)\s*(\d+(?:\.\d+){0,3})',
    re.IGNORECASE
)
VERSION_RANGE_PATTERN = re.compile(
    r'(\d+(?:\.\d+){0,3})\s*(?:through|to|-|thru)\s*(\d+(?:\.\d+){0,3})',
    re.IGNORECASE
)


def normalize_product(text: str) -> str:
    """
    Normalize product name using alias map.
    
    Args:
        text: Raw product/title text
        
    Returns:
        Normalized product name
        
    Examples:
        "Google Chrome 120.0.1" → "Chrome"
        "Apache HTTP Server 2.4.50" → "Apache"
        "Microsoft Windows 10" → "Windows"
    """
    if not text:
        return "Unknown"
    
    text_lower = text.lower().strip()
    
    # Try exact alias match first
    for alias, canonical in PRODUCT_ALIASES.items():
        if alias in text_lower:
            return canonical
    
    # Fallback: extract first word (capitalized)
    words = text.split()
    if words:
        return words[0].capitalize()
    
    return "Unknown"


def extract_cves(text: str) -> List[str]:
    """
    Extract all CVE IDs from text.
    
    Args:
        text: Text to search for CVEs
        
    Returns:
        Sorted list of unique CVE IDs (uppercase)
        
    Example:
        "Chrome vulnerability (CVE-2024-12345, CVE-2024-12346)"
        → ['CVE-2024-12345', 'CVE-2024-12346']
    """
    if not text:
        return []
    
    cves = CVE_PATTERN.findall(text)
    return sorted(set(cve.upper() for cve in cves))


def extract_qid(text: str) -> Optional[str]:
    """
    Extract Qualys QID from text.
    
    Args:
        text: Text to search for QID
        
    Returns:
        QID in format "QID-12345" or None
        
    Example:
        "QID: 38643" → "QID-38643"
    """
    if not text:
        return None
    
    match = QID_PATTERN.search(text)
    if match:
        return f"QID-{match.group(1)}"
    return None


def extract_plugin_id(text: str) -> Optional[str]:
    """
    Extract Nessus/Tenable Plugin ID from text.
    
    Args:
        text: Text to search for Plugin ID
        
    Returns:
        Plugin ID in format "PLUGIN-12345" or None
        
    Example:
        "Plugin ID: 12345" → "PLUGIN-12345"
    """
    if not text:
        return None
    
    match = PLUGIN_PATTERN.search(text)
    if match:
        return f"PLUGIN-{match.group(1)}"
    return None


def extract_primary_ids(title: str, description: str = "") -> List[str]:
    """
    Extract primary vulnerability identifiers.
    Priority: CVE > QID > Plugin ID
    
    Args:
        title: Vulnerability title
        description: Vulnerability description (optional)
        
    Returns:
        List of IDs (CVEs first, then QID/Plugin)
        
    Example:
        title="Chrome Multiple Vulnerabilities (CVE-2024-12345)"
        description="Also see CVE-2024-12346. QID: 38643"
        → ['CVE-2024-12345', 'CVE-2024-12346', 'QID-38643']
    """
    combined_text = f"{title} {description}"
    
    # Extract CVEs (highest priority)
    cves = extract_cves(combined_text)
    if cves:
        return cves
    
    # Extract QID (Qualys)
    qid = extract_qid(combined_text)
    if qid:
        return [qid]
    
    # Extract Plugin ID (Nessus)
    plugin = extract_plugin_id(combined_text)
    if plugin:
        return [plugin]
    
    return []


def extract_version(text: str) -> Optional[str]:
    """
    Extract version number from text.
    
    Args:
        text: Text containing version info
        
    Returns:
        Version string or None
        
    Examples:
        "Affects version 2.4.50" → "2.4.50"
        "Chrome 120.0.1" → "120.0.1"
    """
    if not text:
        return None
    
    # Try version keyword pattern first
    match = VERSION_PATTERN.search(text)
    if match:
        return match.group(1)
    
    # Try standalone version pattern (e.g., "2.4.50")
    match = re.search(r'\b(\d+\.\d+(?:\.\d+)?(?:\.\d+)?)\b', text)
    if match:
        return match.group(1)
    
    return None


def extract_required_version(text: str) -> Optional[str]:
    """
    Extract required/affected version from text.
    Returns major.minor only for stability.
    
    Args:
        text: Combined title + description text
        
    Returns:
        Major.minor version or None
        
    Examples:
        "Affects 2.4.0 through 2.4.52" → "2.4"
        "Chrome 120.0.1" → "120.0"
        "Upgrade to 2.4.53" → "2.4"
    """
    version = extract_version(text)
    if not version:
        return None
    
    # Return major.minor only
    parts = version.split('.')
    if len(parts) >= 2:
        return f"{parts[0]}.{parts[1]}"
    elif len(parts) == 1:
        return f"{parts[0]}.0"
    
    return None


def make_canonical_key(product: str, primary_ids: List[str], required_version: Optional[str]) -> str:
    """
    Generate canonical key for vulnerability.
    
    Format: {product}::{primary_id}::{required_version}
    
    Args:
        product: Normalized product name
        primary_ids: List of vulnerability IDs (CVE, QID, Plugin)
        required_version: Major.minor version or None
        
    Returns:
        Canonical key string
        
    Examples:
        ("Chrome", ["CVE-2024-12345"], "120.0") → "Chrome::CVE-2024-12345::120.0"
        ("Apache", ["CVE-2024-5678"], "2.4") → "Apache::CVE-2024-5678::2.4"
        ("Qualys", ["QID-38643"], None) → "Qualys::QID-38643::n/a"
    """
    primary_id = primary_ids[0] if primary_ids else "UNKNOWN"
    version = required_version if required_version else "n/a"
    
    return f"{product}::{primary_id}::{version}"


def templated_title(product: str, primary_ids: List[str], required_version: Optional[str]) -> str:
    """
    Generate human-readable templated title.
    
    Format: {product} {primary_id} (requires ≥{version})
    
    Args:
        product: Normalized product name
        primary_ids: List of vulnerability IDs
        required_version: Major.minor version or None
        
    Returns:
        Templated title string
        
    Examples:
        ("Chrome", ["CVE-2024-12345"], "120.0") 
        → "Chrome CVE-2024-12345 (requires ≥120.0)"
        
        ("Apache", ["CVE-2024-5678"], "2.4") 
        → "Apache CVE-2024-5678 (requires ≥2.4)"
        
        ("Qualys", ["QID-38643"], None) 
        → "Qualys QID-38643"
    """
    primary_id = primary_ids[0] if primary_ids else "UNKNOWN"
    
    if required_version and required_version != "n/a":
        return f"{product} {primary_id} (requires ≥{required_version})"
    else:
        return f"{product} {primary_id}"


def parse_version(version_str: str) -> Tuple[int, ...]:
    """
    Parse version string into tuple for comparison.
    
    Args:
        version_str: Version string (e.g., "2.4.50")
        
    Returns:
        Tuple of integers (e.g., (2, 4, 50))
        
    Examples:
        "2.4.50" → (2, 4, 50)
        "120.0" → (120, 0)
        "10" → (10,)
    """
    try:
        return tuple(int(x) for x in version_str.split('.'))
    except (ValueError, AttributeError):
        return (0,)


def versions_match_at_major_minor(v1: str, v2: str) -> bool:
    """
    Check if two versions match at major.minor granularity.
    
    Args:
        v1: First version string
        v2: Second version string
        
    Returns:
        True if major.minor parts match
        
    Examples:
        ("2.4.50", "2.4.51") → True
        ("2.4.50", "2.5.0") → False
        ("120.0.1", "120.0.2") → True
        ("120.0", "121.0") → False
    """
    parts1 = parse_version(v1)[:2]  # Take first 2 parts
    parts2 = parse_version(v2)[:2]
    return parts1 == parts2


def version_is_stricter(v1: str, v2: str) -> bool:
    """
    Check if v1 is a stricter (higher) version than v2.
    
    Args:
        v1: First version string
        v2: Second version string
        
    Returns:
        True if v1 > v2
        
    Examples:
        ("2.4.52", "2.4.50") → True
        ("2.4.50", "2.4.52") → False
        ("120.0.2", "120.0.1") → True
    """
    return parse_version(v1) > parse_version(v2)


def qa_emit(qa_list: List[Dict], type_: str, detail: str, 
            linked_key: str = "", linked_poam: str = "", 
            severity: str = "INFO", recommendation: str = ""):
    """
    Add entry to QA report list.
    
    Args:
        qa_list: List to append QA entry to
        type_: QA issue type (e.g., "STATUS_MISMATCH")
        detail: Detailed description
        linked_key: Related canonical key (optional)
        linked_poam: Related POA&M ID (optional)
        severity: BLOCKER, WARNING, or INFO
        recommendation: Suggested action (optional)
    """
    qa_list.append({
        'type': type_,
        'severity': severity,
        'detail': detail,
        'linked_key': linked_key,
        'linked_poam_id': linked_poam,
        'recommendation': recommendation
    })


# Test/validation functions
if __name__ == '__main__':
    print("Testing Canonical Key System...")
    
    # Test 1: Product normalization
    print("\n1. Product Normalization:")
    test_products = [
        "Google Chrome 120.0.1",
        "Apache HTTP Server 2.4.50",
        "Microsoft Windows 10",
        "Unknown Product"
    ]
    for prod in test_products:
        print(f"  {prod} → {normalize_product(prod)}")
    
    # Test 2: CVE extraction
    print("\n2. CVE Extraction:")
    test_text = "Chrome vulnerability (CVE-2024-12345, CVE-2024-12346) affects version 120.x"
    cves = extract_cves(test_text)
    print(f"  Text: {test_text}")
    print(f"  CVEs: {cves}")
    
    # Test 3: Primary ID extraction
    print("\n3. Primary ID Extraction:")
    title = "Chrome Multiple Vulnerabilities"
    desc = "CVE-2024-12345, CVE-2024-12346. QID: 38643"
    ids = extract_primary_ids(title, desc)
    print(f"  Title: {title}")
    print(f"  Desc: {desc}")
    print(f"  IDs: {ids}")
    
    # Test 4: Version extraction
    print("\n4. Version Extraction:")
    test_versions = [
        "Affects version 2.4.50",
        "Chrome 120.0.1 Multiple Vulnerabilities",
        "Upgrade to 2.4.53 or later"
    ]
    for text in test_versions:
        version = extract_required_version(text)
        print(f"  {text} → {version}")
    
    # Test 5: Canonical key generation
    print("\n5. Canonical Key Generation:")
    test_cases = [
        ("Chrome", ["CVE-2024-12345"], "120.0"),
        ("Apache", ["CVE-2024-5678"], "2.4"),
        ("Qualys", ["QID-38643"], None)
    ]
    for product, ids, version in test_cases:
        key = make_canonical_key(product, ids, version)
        title = templated_title(product, ids, version)
        print(f"  {product}, {ids}, {version}")
        print(f"    Key: {key}")
        print(f"    Title: {title}")
    
    # Test 6: Version comparison
    print("\n6. Version Comparison:")
    test_comparisons = [
        ("2.4.50", "2.4.51"),
        ("2.4.50", "2.5.0"),
        ("120.0.1", "120.0.2"),
        ("120.0", "121.0")
    ]
    for v1, v2 in test_comparisons:
        match = versions_match_at_major_minor(v1, v2)
        stricter = version_is_stricter(v2, v1)
        print(f"  {v1} vs {v2}: match={match}, {v2} stricter={stricter}")
    
    print("\n✅ All tests complete!")

"""
Helper functions for vulnerability grouping and classification.
Extracted from original_processor.py for better maintainability.
"""

import re
import logging
from typing import Dict, Set, Optional
import pandas as pd

from .config import APPLICATION_GROUPS, POC_ASSIGNMENTS

logger = logging.getLogger(__name__)


def normalize_operating_system(os_string: str) -> str:
    """
    Normalize operating system string for consistent grouping.
    
    Args:
        os_string: Raw OS string from vulnerability scan
        
    Returns:
        Normalized OS category
    """
    # Handle dict or non-string inputs
    if isinstance(os_string, dict):
        # If it's a dict, try to get a string value
        os_string = str(os_string.get('name', os_string.get('value', '')))
    
    # Convert to string if not already
    os_string = str(os_string) if os_string is not None else ""
    
    if not os_string or os_string.lower() in ["", "nan", "none"]:
        return "Unknown_OS"
    
    os_lower = os_string.lower()
    
    # Windows variants
    if "windows 10" in os_lower or "microsoft windows 10" in os_lower:
        return "Windows_10"
    elif "windows 11" in os_lower or "microsoft windows 11" in os_lower:
        return "Windows_11"
    elif any(server in os_lower for server in ["windows server 2016", "windows server 2019", "windows server 2022", "server 2016", "server 2019", "server 2022"]):
        return "Windows_Server"
    elif "windows server" in os_lower or "microsoft windows server" in os_lower:
        return "Windows_Server"
    elif "windows 2008" in os_lower or "windows 7" in os_lower:
        return "Windows_Legacy"
    
    # macOS
    elif "macos" in os_lower:
        return "macOS"
    
    # Linux variants
    elif "amazon linux" in os_lower:
        return "Amazon_Linux"
    elif "red hat" in os_lower or "redhat" in os_lower:
        return "Red_Hat_Linux"
    elif "oracle enterprise linux" in os_lower:
        return "Oracle_Linux"
    elif "ubuntu" in os_lower:
        return "Ubuntu_Linux"
    elif "linux" in os_lower:
        return "Linux"
    
    # VMware
    elif "vmware esxi" in os_lower:
        return "VMware_ESXi"
    elif "vmware vcenter" in os_lower:
        return "VMware_vCenter"
    
    # Network devices
    elif "cisco ios" in os_lower:
        return "Cisco_IOS"
    elif "cisco device" in os_lower or "cisco adaptive security" in os_lower:
        return "Cisco_Device"
    elif "netscaler" in os_lower:
        return "NetScaler"
    
    # Printers and other devices
    elif "printer" in os_lower or "lexmark" in os_lower or "xerox" in os_lower:
        return "Printer_Device"
    elif "geist micro" in os_lower:
        return "Environmental_Monitor"
    
    # Catch remaining Windows variants
    elif "windows" in os_lower:
        return "Windows_Other"
    
    return "Other_Device"


def get_major_os_category(normalized_os: str) -> str:
    """
    Get major OS category to reduce over-grouping.
    
    Args:
        normalized_os: Normalized OS string
        
    Returns:
        Major OS category
    """
    if normalized_os.startswith("Windows"):
        return "Windows"
    elif normalized_os == "Linux":
        return "Linux"
    elif normalized_os == "Network_Device":
        return "Network"
    else:
        return "Other"


def extract_vulnerability_pattern(title: str) -> str:
    """
    Extract application category for BMC-style patch deployment grouping.
    Uses smart sub-categorization to distinguish product lines while consolidating variants.
    
    Args:
        title: Vulnerability title
        
    Returns:
        Application pattern identifier
    """
    title_lower = title.lower()
    
    # ========== ORACLE PRODUCTS (Sub-categorized) ==========
    # Oracle has multiple distinct product lines that should be separate POAMs
    if "oracle" in title_lower:
        # Oracle Database
        if any(db in title_lower for db in ["database", "oracle db", "oracle rdbms"]):
            return "Oracle_Database"
        # Oracle Java SE (Standard Edition)
        elif any(java_se in title_lower for java_se in ["java se", "java standard edition", "jdk"]):
            return "Oracle_Java_SE"
        # Oracle Java Runtime (JRE for endpoints)
        elif any(jre in title_lower for jre in ["java runtime", "jre", "java(tm)"]):
            return "Oracle_Java_Runtime"
        # Oracle Virtualization (VirtualBox, VM)
        elif any(virt in title_lower for virt in ["virtualbox", "vm manager", "virtualization"]):
            return "Oracle_Virtualization"
        # Generic Oracle (fallback)
        else:
            return "Oracle_Products"
    
    # ========== APACHE PRODUCTS (Sub-categorized) ==========
    # Apache has multiple distinct products that should be separate POAMs
    if "apache" in title_lower:
        # Apache Tomcat (application server)
        if "tomcat" in title_lower:
            return "Apache_Tomcat"
        # Apache HTTP/Web Server
        elif any(web in title_lower for web in ["http", "httpd", "web server"]):
            return "Apache_HTTP_Server"
        # Apache Struts (web framework)
        elif "struts" in title_lower:
            return "Apache_Struts"
        # Apache Commons (libraries)
        elif "commons" in title_lower:
            return "Apache_Commons_Libraries"
        # Apache Subversion (version control)
        elif "subversion" in title_lower or "svn" in title_lower:
            return "Apache_Subversion"
        # Apache Maven (build tool)
        elif "maven" in title_lower:
            return "Apache_Maven"
        # Generic Apache (fallback)
        else:
            return "Apache_Products"
    
    # ========== JAVA (Consolidated - non-Oracle) ==========
    # Consolidate all Java variants that aren't Oracle-specific
    if any(java in title_lower for java in ["java", "jre", "jdk"]) and "oracle" not in title_lower:
        return "Java_Runtime_Environment"
    
    # ========== PYTHON (Consolidated with exceptions) ==========
    if "python" in title_lower:
        # VS Code Python Extension is separate
        if "visual studio code" in title_lower or "vscode" in title_lower:
            return "Visual_Studio_Code_Python_Extension"
        # All other Python consolidated
        else:
            return "Python_Runtime"
    
    # ========== ZOOM (Consolidated) ==========
    # Consolidate all Zoom variants (Desktop, Workplace, Apps, Client)
    if "zoom" in title_lower:
        return "Zoom_Desktop_Client"
    
    # ========== GIT (Consolidated with exceptions) ==========
    if "git" in title_lower:
        # Exclude false positives (Snagit, Logitech)
        if any(exclude in title_lower for exclude in ["snagit", "logitech"]):
            pass  # Fall through to other logic
        # Docker Git vulnerability
        elif "docker" in title_lower:
            return "Docker_Engine"
        # Actual Git
        else:
            return "Git_Version_Control"
    
    # ========== MICROSOFT PRODUCTS (Well-categorized) ==========
    # Microsoft Office Suite (all Office apps together)
    if any(office in title_lower for office in ["microsoft office", "ms office", "word", "excel", "powerpoint", "outlook", "access", "onenote", "visio", "project"]):
        return "Microsoft_Office_Suite"
    
    # Microsoft Teams (consolidated)
    if "teams" in title_lower and "microsoft" in title_lower:
        return "Microsoft_Teams"
    
    # Microsoft SQL Server
    if any(sql in title_lower for sql in ["sql server", "microsoft sql", "mssql"]):
        return "Microsoft_SQL_Server"
    
    # Microsoft Visual Studio Code (not Python extension)
    if any(vscode in title_lower for vscode in ["visual studio code", "vscode"]) and "python" not in title_lower:
        return "Microsoft_Visual_Studio_Code"
    
    # ========== WEB BROWSERS (Consolidated) ==========
    if any(browser in title_lower for browser in ["chrome", "chromium"]):
        return "Google_Chrome_Browser"
    elif any(browser in title_lower for browser in ["firefox", "mozilla"]):
        return "Mozilla_Firefox_Browser"
    elif any(browser in title_lower for browser in ["edge", "internet explorer"]):
        return "Microsoft_Browser_Suite"
    
    # ========== ADOBE PRODUCTS (Consolidated) ==========
    if any(adobe in title_lower for adobe in ["adobe", "acrobat", "reader", "flash", "photoshop", "illustrator"]):
        return "Adobe_Product_Suite"
    
    # ========== DATABASE SYSTEMS ==========
    if "mysql" in title_lower:
        return "MySQL_Database"
    elif "postgresql" in title_lower:
        return "PostgreSQL_Database"
    elif "mongodb" in title_lower:
        return "MongoDB_Database"
    
    # ========== WEB SERVERS (Non-Apache) ==========
    if "nginx" in title_lower:
        return "Nginx_Web_Server"
    elif "iis" in title_lower:
        return "Microsoft_IIS_Server"
    
    # ========== OPERATING SYSTEM UPDATES ==========
    # Keep OS-specific for actual OS patches
    if any(win in title_lower for win in ["windows", "microsoft windows", "kb", "ms-"]):
        return "Windows_Operating_System"
    elif any(linux in title_lower for linux in ["linux", "ubuntu", "centos", "redhat", "debian", "kernel"]):
        return "Linux_Operating_System"
    
    # ========== NETWORK INFRASTRUCTURE ==========
    if any(net in title_lower for net in ["cisco", "juniper", "palo alto", "fortinet", "router", "switch", "firewall"]):
        return "Network_Infrastructure"
    
    # ========== SSL/TLS/CRYPTOGRAPHIC (Consolidated) ==========
    if any(crypto in title_lower for crypto in ["ssl", "tls", "certificate", "openssl", "encryption"]):
        return "Cryptographic_Components"
    
    # ========== OTHER APPLICATIONS (Consolidated) ==========
    if "vmware" in title_lower:
        return "VMware_Products"
    elif "citrix" in title_lower:
        return "Citrix_Products"
    elif "lotus" in title_lower or "notes" in title_lower:
        return "IBM_Lotus_Notes"
    elif "docker" in title_lower:
        return "Docker_Engine"
    elif "kubernetes" in title_lower or "k8s" in title_lower:
        return "Kubernetes"
    
    # Try to extract main application name for other cases
    app_match = re.search(r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\b', title)
    if app_match:
        app_name = app_match.group(1).replace(' ', '_')
        return f"{app_name}_Application"
    
    return "Other_Applications"


def get_consolidated_os_list(os_set: Set[str]) -> str:
    """
    Consolidate detailed OS versions into clean categories for POA&M display.
    
    Args:
        os_set: Set of OS strings
        
    Returns:
        Formatted OS list string
    """
    if not os_set:
        return ""
    
    # Count occurrences of each normalized OS type
    os_counts = {}
    for os_string in os_set:
        normalized = normalize_operating_system(os_string)
        clean_name = {
            "Windows_10": "Windows 10",
            "Windows_11": "Windows 11", 
            "Windows_Server": "Windows Server",
            "Windows_Legacy": "Windows Legacy",
            "Windows_Other": "Windows (Other)",
            "macOS": "macOS",
            "Amazon_Linux": "Amazon Linux",
            "Red_Hat_Linux": "Red Hat Linux",
            "Oracle_Linux": "Oracle Linux", 
            "Ubuntu_Linux": "Ubuntu Linux",
            "Linux": "Linux",
            "VMware_ESXi": "VMware ESXi",
            "VMware_vCenter": "VMware vCenter",
            "Cisco_IOS": "Cisco IOS",
            "Cisco_Device": "Cisco Device",
            "NetScaler": "NetScaler",
            "Printer_Device": "Printer",
            "Environmental_Monitor": "Environmental Monitor",
            "Unknown_OS": "Unknown",
            "Other_Device": "Other"
        }.get(normalized, normalized.replace("_", " "))
        
        os_counts[clean_name] = os_counts.get(clean_name, 0) + 1
    
    # Format as "OS (count)" for multiple instances
    result_parts = []
    for os_name, count in sorted(os_counts.items()):
        if count > 1:
            result_parts.append(f"{os_name} ({count})")
        else:
            result_parts.append(os_name)
    
    return "; ".join(result_parts)


def assign_poc_by_os(os_string: str) -> str:
    """
    Assign POC based on operating system using pattern matching.
    Handles multiple OS strings separated by semicolons and counts like "Windows Server (3)".
    
    Args:
        os_string: Operating system string (can be raw, normalized, or multi-OS)
                   Examples: "Windows Server", "Amazon Linux (3); Windows 10 (2)"
        
    Returns:
        POC name based on OS match (prioritizes first/highest count OS)
    """
    if not os_string:
        return POC_ASSIGNMENTS["default"]
    
    # Convert to lowercase and replace underscores with spaces for normalized format
    os_lower = str(os_string).lower().replace('_', ' ')
    
    # If multiple OS separated by semicolon, take the first one (usually highest count)
    if ';' in os_lower:
        os_lower = os_lower.split(';')[0].strip()
    
    # Remove count indicators like "(3)" or "(2)"
    import re
    os_lower = re.sub(r'\s*\(\d+\)\s*', '', os_lower).strip()
    
    # Priority patterns (order matters - more specific first)
    # Windows Server should be checked before generic "windows"
    priority_patterns = [
        "windows server", "server 2022", "server 2019", "server 2016", "server 2012",
        "windows 11", "windows 10", "windows 8", "windows 7",
        "red hat", "rhel", "amazon linux", "ubuntu", "centos", "debian", "fedora", "suse",
        "cisco", "juniper", "palo alto", "fortinet", "arista",
        "router", "switch", "firewall",
        "linux", "unix"
    ]
    
    # Check priority patterns first
    for pattern in priority_patterns:
        if pattern in os_lower:
            return POC_ASSIGNMENTS.get(pattern, POC_ASSIGNMENTS["default"])
    
    # Fallback: check all patterns in POC_ASSIGNMENTS
    for pattern, poc in POC_ASSIGNMENTS.items():
        if pattern != "default" and pattern in os_lower:
            return poc
    
    # No match found, return default
    return POC_ASSIGNMENTS["default"]


def determine_application_group(title: str) -> Dict[str, str]:
    """
    Enhanced application grouping with pattern matching.
    
    Args:
        title: Vulnerability title
        
    Returns:
        Dictionary with group, family, and control information
    """
    title_lower = title.lower()
    
    # Check against application groups (exact matches first)
    for keyword, group_info in APPLICATION_GROUPS.items():
        if keyword in title_lower:
            return group_info
    
    # More aggressive pattern matching for common vulnerability types
    
    # Operating System patches
    if any(os_word in title_lower for os_word in ["microsoft", "windows", "kb", "ms-", "ms1", "ms2"]):
        return {"group": "Microsoft Windows OS", "family": "SI", "control": "SI-2"}
    
    if any(linux_word in title_lower for linux_word in ["linux", "ubuntu", "centos", "redhat", "debian", "kernel"]):
        return {"group": "Linux Operating System", "family": "SI", "control": "SI-2"}
    
    # Web browsers (more patterns)
    if any(chrome_word in title_lower for chrome_word in ["chrome", "chromium"]):
        return {"group": "Google Chrome Browser", "family": "SI", "control": "SI-2"}
    
    if any(firefox_word in title_lower for firefox_word in ["firefox", "mozilla"]):
        return {"group": "Mozilla Firefox Browser", "family": "SI", "control": "SI-2"}
    
    # Office applications
    if any(office_word in title_lower for office_word in ["office", "word", "excel", "powerpoint", "outlook"]):
        return {"group": "Microsoft Office Suite", "family": "SI", "control": "SI-2"}
    
    # Adobe products
    if any(adobe_word in title_lower for adobe_word in ["adobe", "acrobat", "reader", "flash", "photoshop"]):
        return {"group": "Adobe Products", "family": "SI", "control": "SI-2"}
    
    # Java runtime
    if any(java_word in title_lower for java_word in ["java", "jre", "jdk", "oracle java"]):
        return {"group": "Java Runtime Environment", "family": "SI", "control": "SI-2"}
    
    # Web servers
    if any(web_word in title_lower for web_word in ["apache", "nginx", "iis", "tomcat"]):
        return {"group": "Web Server Software", "family": "SI", "control": "SI-2"}
    
    # Database systems
    if any(db_word in title_lower for db_word in ["mysql", "postgresql", "oracle", "sql server", "mongodb"]):
        return {"group": "Database Software", "family": "SI", "control": "SI-2"}
    
    # Try to extract application name from title
    app_name = extract_application_name(title)
    if app_name:
        return {
            "group": f"{app_name} Software",
            "family": "SI",
            "control": "SI-2"
        }
    
    # Group by vulnerability type if no application found
    if any(vuln_type in title_lower for vuln_type in ["buffer overflow", "stack overflow"]):
        return {"group": "Buffer Overflow Vulnerabilities", "family": "SI", "control": "SI-16"}
    
    if any(vuln_type in title_lower for vuln_type in ["injection", "sql injection", "xss"]):
        return {"group": "Injection Vulnerabilities", "family": "SI", "control": "SI-10"}
    
    if any(vuln_type in title_lower for vuln_type in ["authentication", "login", "password"]):
        return {"group": "Authentication Vulnerabilities", "family": "AC", "control": "AC-2"}
    
    if any(vuln_type in title_lower for vuln_type in ["ssl", "tls", "certificate", "encryption"]):
        return {"group": "Cryptographic Vulnerabilities", "family": "SC", "control": "SC-13"}
    
    # Default grouping for unmatched items
    return {
        "group": "Other Security Vulnerabilities",
        "family": "SI",
        "control": "SI-2"
    }


def extract_application_name(title: str) -> Optional[str]:
    """
    Extract application name from vulnerability title using pattern matching.
    
    Args:
        title: Vulnerability title
        
    Returns:
        Extracted application name or None
    """
    patterns = [
        r'^([A-Za-z\s]+?)\s+(?:vulnerability|patch|update|advisory)',
        r'in\s+([A-Za-z\s]+?)\s+(?:version|v\d)',
        r'([A-Za-z\s]+?)\s+(?:Remote|Local|Buffer|Stack)',
        r'Microsoft\s+([A-Za-z\s]+?)(?:\s+\d|\s+vulnerability)',
        r'Adobe\s+([A-Za-z\s]+?)(?:\s+\d|\s+vulnerability)',
        r'Oracle\s+([A-Za-z\s]+?)(?:\s+\d|\s+vulnerability)'
    ]
    
    for pattern in patterns:
        match = re.search(pattern, title, re.IGNORECASE)
        if match:
            app_name = match.group(1).strip()
            if len(app_name) > 2 and not app_name.lower() in ["the", "and", "for", "with"]:
                return app_name.title()
    
    return None

"""
Configuration module for POA&M Vulnerability Scan Tool
Contains all system constants, mappings, and configuration settings.
"""

# System Configuration
SYSTEM_CODE = "FECCI"

# SLA Days by Severity Level (Scan Finding → POA&M Creation)
# How long before a scan finding becomes a formal POA&M
SLA_DAYS = {
    "Critical": 30,
    "High": 60,
    "Moderate": 90,
    "Medium": 90,
    "Low": 120
}

# POA&M Remediation Timeline (After POA&M is Created)
# How long to remediate the POA&M once it's created
POAM_REMEDIATION_DAYS = {
    "Critical": 15,
    "High": 30,
    "Moderate": 60,
    "Medium": 60,
    "Low": 180
}

# Status definitions
STATUS_DEFINITIONS = {
    "Ongoing / In Process": "POA&M is being actively worked on within timeline",
    "Overdue - Needs Review": "POA&M is past due date. Requires manual review for risk acceptance or extension.",
    "Risk Accepted": "Risk has been formally accepted by management",
    "False Positive": "Finding determined to be a false positive",
    "Completed": "POA&M has been remediated and closed"
}

# Actions available for "Overdue - Needs Review" POA&Ms
OVERDUE_ACTIONS = {
    "extend": "Extend remediation timeline (requires justification)",
    "risk_accept": "Accept risk (requires management approval)",
    "false_positive": "Mark as false positive (requires validation)",
    "remediate": "Update status to ongoing with new timeline"
}

# POC Assignments by Operating System
# Role-based assignments (no personal names for privacy/security)
# Uses pattern matching on OS strings from scan data
POC_ASSIGNMENTS = {
    # Windows Desktop
    "windows 10": "Windows Desktop Administrator",
    "windows 11": "Windows Desktop Administrator",
    "windows 7": "Windows Desktop Administrator",
    "windows 8": "Windows Desktop Administrator",
    
    # Windows Server
    "windows server": "Windows Server Administrator",
    "server 2016": "Windows Server Administrator",
    "server 2019": "Windows Server Administrator",
    "server 2022": "Windows Server Administrator",
    "server 2012": "Windows Server Administrator",
    
    # Linux/Unix
    "linux": "Linux Systems Administrator",
    "ubuntu": "Linux Systems Administrator",
    "centos": "Linux Systems Administrator",
    "red hat": "Linux Systems Administrator",
    "rhel": "Linux Systems Administrator",
    "debian": "Linux Systems Administrator",
    "fedora": "Linux Systems Administrator",
    "suse": "Linux Systems Administrator",
    "unix": "Linux Systems Administrator",
    "amazon linux": "Linux Systems Administrator",
    
    # Network Devices
    "cisco": "Network Infrastructure Administrator",
    "juniper": "Network Infrastructure Administrator",
    "palo alto": "Network Infrastructure Administrator",
    "fortinet": "Network Infrastructure Administrator",
    "arista": "Network Infrastructure Administrator",
    "router": "Network Infrastructure Administrator",
    "switch": "Network Infrastructure Administrator",
    "firewall": "Network Infrastructure Administrator",
    
    # Default fallback
    "default": "System Administrator"
}

# POC Dropdown Options for GUI (role-based, no personal names)
POC_DROPDOWN_OPTIONS = [
    "FEC Security Team",
    "Windows Desktop Administrator",
    "Windows Server Administrator",
    "Linux Systems Administrator",
    "Network Administrator",
    "Network Infrastructure Administrator",
    "System Administrator"
]

# Default values for POA&M fields
DEFAULT_SOURCE = "Qualys Vulnerability Scan"
DEFAULT_RESOURCES = "IT Security Team, System Administrators"

# Expected CSV Columns from Qualys Export
CSV_COLUMNS = [
    # Core
    "CVE", "CVE-Description", "QID", "Title", "Severity",
    # Dates & status
    "Last Detected", "First Detected", "Status",
    # Asset identity
    "Asset Name", "Asset IPV4", "Asset IP", "DNS", "NetBIOS",
    # Remediation & details
    "Solution", "Results",
    # Tags & categories
    "Asset Tags", "Asset Tag", "Category",
    # Scoring & OS
    "CVSS Rating", "Operating System", "TruRisk Score",
    # Flags
    "Ignored", "False Positive"
]

# Severity Color Mapping for Excel Output
SEVERITY_COLORS = {
    "Critical": "FF0000",  # Red
    "High": "FFA500",     # Orange
    "Moderate": "FFFF00", # Yellow
    "Medium": "FFFF00",   # Yellow
    "Low": "00FF00"       # Green
}

# Date Format Patterns (try in order)
DATE_FORMATS = [
    "%Y-%m-%d",
    "%m/%d/%Y",
    "%d-%b-%Y",
    "%Y/%m/%d"
]

# Application Grouping Rules - Enhanced for better categorization
APPLICATION_GROUPS = {
    # Web Browsers
    "chrome": {"group": "Google Chrome Browser", "family": "SI", "control": "SI-2"},
    "firefox": {"group": "Mozilla Firefox Browser", "family": "SI", "control": "SI-2"},
    "edge": {"group": "Microsoft Edge Browser", "family": "SI", "control": "SI-2"},
    "internet explorer": {"group": "Internet Explorer Browser", "family": "SI", "control": "SI-2"},
    "safari": {"group": "Safari Browser", "family": "SI", "control": "SI-2"},
    
    # Communication & Collaboration
    "zoom": {"group": "Zoom Communications", "family": "SI", "control": "SI-2"},
    "teams": {"group": "Microsoft Teams", "family": "SI", "control": "SI-2"},
    "skype": {"group": "Skype Communications", "family": "SI", "control": "SI-2"},
    "slack": {"group": "Slack Communications", "family": "SI", "control": "SI-2"},
    
    # Adobe Products
    "adobe": {"group": "Adobe Products", "family": "SI", "control": "SI-2"},
    "acrobat": {"group": "Adobe Acrobat/Reader", "family": "SI", "control": "SI-2"},
    "flash": {"group": "Adobe Flash Player", "family": "SI", "control": "SI-2"},
    "photoshop": {"group": "Adobe Photoshop", "family": "SI", "control": "SI-2"},
    
    # Microsoft Office
    "office": {"group": "Microsoft Office Suite", "family": "SI", "control": "SI-2"},
    "word": {"group": "Microsoft Word", "family": "SI", "control": "SI-2"},
    "excel": {"group": "Microsoft Excel", "family": "SI", "control": "SI-2"},
    "powerpoint": {"group": "Microsoft PowerPoint", "family": "SI", "control": "SI-2"},
    "outlook": {"group": "Microsoft Outlook", "family": "SI", "control": "SI-2"},
    
    # Operating Systems
    "windows": {"group": "Microsoft Windows OS", "family": "SI", "control": "SI-2"},
    "linux": {"group": "Linux Operating System", "family": "SI", "control": "SI-2"},
    "ubuntu": {"group": "Ubuntu Linux", "family": "SI", "control": "SI-2"},
    "centos": {"group": "CentOS Linux", "family": "SI", "control": "SI-2"},
    "redhat": {"group": "Red Hat Linux", "family": "SI", "control": "SI-2"},
    
    # Web Servers
    "apache": {"group": "Apache Web Server", "family": "SI", "control": "SI-2"},
    "nginx": {"group": "Nginx Web Server", "family": "SI", "control": "SI-2"},
    "iis": {"group": "Microsoft IIS", "family": "SI", "control": "SI-2"},
    
    # Databases
    "mysql": {"group": "MySQL Database", "family": "SI", "control": "SI-2"},
    "postgresql": {"group": "PostgreSQL Database", "family": "SI", "control": "SI-2"},
    "oracle": {"group": "Oracle Database", "family": "SI", "control": "SI-2"},
    "sql server": {"group": "Microsoft SQL Server", "family": "SI", "control": "SI-2"},
    "mongodb": {"group": "MongoDB Database", "family": "SI", "control": "SI-2"},
    
    # Java & Runtime Environments
    "java": {"group": "Java Runtime Environment", "family": "SI", "control": "SI-2"},
    "jre": {"group": "Java Runtime Environment", "family": "SI", "control": "SI-2"},
    "jdk": {"group": "Java Development Kit", "family": "SI", "control": "SI-2"},
    ".net": {"group": "Microsoft .NET Framework", "family": "SI", "control": "SI-2"},
    "python": {"group": "Python Runtime", "family": "SI", "control": "SI-2"},
    
    # Security Software
    "antivirus": {"group": "Antivirus Software", "family": "SI", "control": "SI-3"},
    "mcafee": {"group": "McAfee Security Products", "family": "SI", "control": "SI-3"},
    "symantec": {"group": "Symantec Security Products", "family": "SI", "control": "SI-3"},
    "norton": {"group": "Norton Security Products", "family": "SI", "control": "SI-3"},
    
    # Network & Infrastructure
    "ssh": {"group": "SSH Services", "family": "AC", "control": "AC-17"},
    "ftp": {"group": "FTP Services", "family": "SC", "control": "SC-8"},
    "telnet": {"group": "Telnet Services", "family": "AC", "control": "AC-17"},
    "snmp": {"group": "SNMP Services", "family": "SC", "control": "SC-23"},
    
    # Virtualization
    "vmware": {"group": "VMware Products", "family": "SI", "control": "SI-2"},
    "virtualbox": {"group": "VirtualBox", "family": "SI", "control": "SI-2"},
    "hyper-v": {"group": "Microsoft Hyper-V", "family": "SI", "control": "SI-2"},
    
    # Media & Utilities
    "vlc": {"group": "VLC Media Player", "family": "SI", "control": "SI-2"},
    "winrar": {"group": "WinRAR Archive Utility", "family": "SI", "control": "SI-2"},
    "7zip": {"group": "7-Zip Archive Utility", "family": "SI", "control": "SI-2"},
}

# Keywords that indicate vulnerability types for enhanced control mapping
VULNERABILITY_KEYWORDS = {
    "patch": {"family": "SI", "control": "SI-2"},
    "update": {"family": "SI", "control": "SI-2"},
    "upgrade": {"family": "SI", "control": "SI-2"},
    "vulnerability": {"family": "SI", "control": "SI-2"},
    "cve": {"family": "SI", "control": "SI-2"},
    "advisory": {"family": "SI", "control": "SI-2"},
    "security": {"family": "SI", "control": "SI-2"},
    "buffer overflow": {"family": "SI", "control": "SI-16"},
    "injection": {"family": "SI", "control": "SI-10"},
    "authentication": {"family": "AC", "control": "AC-2"},
    "authorization": {"family": "AC", "control": "AC-3"},
    "encryption": {"family": "SC", "control": "SC-13"},
    "certificate": {"family": "SC", "control": "SC-17"},
    "ssl": {"family": "SC", "control": "SC-8"},
    "tls": {"family": "SC", "control": "SC-8"},
}

# Default POA&M field values (Note: POC is assigned dynamically by OS)

# Status determination rules
STATUS_RULES = {
    "false_positive_keywords": ["false positive", "fp", "not applicable", "n/a"],
    "risk_accepted_keywords": ["risk accepted", "accepted risk", "waiver"],
    "delayed_keywords": ["delayed", "postponed", "extended"]
}

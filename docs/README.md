# POA&M Vulnerability Scan Tool v2.0

A comprehensive Python application that converts Qualys CSV vulnerability exports into professionally formatted POA&M (Plan of Action & Milestones) Excel reports with enhanced application grouping, risk acceptance tracking, and modern web interface.

## 🚀 Key Features

### 🌐 Modern Web Application (NEW!)
- **Drag & Drop Interface**: Upload CSV files with ease
- **Real-time Progress**: Live status updates during processing
- **Job History**: Track and re-download previous reports
- **AWS Ready**: Full CloudFormation deployment included
- **Docker Support**: Containerized for easy deployment

### 🎯 Enhanced Vulnerability Grouping v2.0
- **Application-First Grouping**: Consolidates across OS platforms (no more Windows_Chrome + Linux_Chrome)
- **Smart Sub-Categorization**: Oracle split into Database/Java SE/Java Runtime, Apache into Tomcat/HTTP Server/etc.
- **Risk Acceptance Tracking**: Automatic splitting of ignored findings into separate POAMs
- **Reduced Report Clutter**: 10-17% fewer POAMs with better organization
- **Comprehensive Coverage**: 50+ application patterns recognized

### 📊 Risk Acceptance Management (NEW!)
- **Automatic POAM Splitting**: Ignored findings get separate "(Risk Accepted)" POAMs
- **Compliance Tracking**: Full audit trail of risk-accepted vulnerabilities
- **Clean Status Logic**: Open, Completed, or Risk Accepted (no partial states)
- **Asset Detail Preserved**: All findings tracked in detail sheet

### 🔧 Advanced Processing
- **Flexible CSV Parsing**: Auto-detects headers even when not on row 1
- **SI-2 Control Mapping**: Enhanced mapping based on vulnerability keywords
- **Rich Finding Descriptions**: Combines CVE descriptions with technical details
- **Baseline Comparison**: Track changes between scans

### 💼 Professional Excel Output
- **Color-Coded Severity**: Visual severity indicators (Critical=Red, High=Orange, etc.)
- **Multiple Worksheets**: POA&M, Summary, Asset Detail, Change Log
- **Excel Formatting**: Frozen headers, auto-filters, optimized column widths
- **Compliance Ready**: Follows standard POA&M format requirements

### 🖥️ Multiple Interface Options
- **Web App**: Modern drag & drop interface (Recommended)
- **GUI Mode**: User-friendly tkinter interface with progress tracking
- **CLI Mode**: Command-line processing for automation and scripting
- **Cross-Platform**: Works on Windows, macOS, and Linux

## 📋 Requirements

- **Python**: 3.10 or higher
- **Operating System**: Windows, macOS, or Linux
- **Dependencies**: pandas, openpyxl, python-dateutil, tkinter (standard library)

## 🛠️ Installation

### 1. Clone or Download
```bash
# Download the project files to your desired location
# Ensure you have the complete poam-tool/ directory structure
```

### 2. Create Virtual Environment (Recommended)
```bash
# Windows
python -m venv .venv
.\.venv\Scripts\activate

# macOS/Linux
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

## 🎯 Usage

### Web Application (Recommended)
```bash
# Start web server
python3 webapp/app.py

# Open browser to http://localhost:5001
```

**Web App Features:**
- Drag & drop CSV upload
- Real-time processing progress
- One-click report download
- Job history and tracking
- Baseline management
- Modern, responsive UI

**See:** [QUICK_START.md](QUICK_START.md) for detailed instructions

### GUI Mode (Desktop Application)
```bash
python main.py
```

**GUI Features:**
- File browser for CSV selection
- Output directory selection
- Real-time processing log
- Progress indicator
- One-click report opening
- Error handling with user-friendly messages

### CLI Mode (For Automation)
```bash
# Basic usage
python main.py --cli "path/to/qualys_export.csv"

# Custom output directory
python main.py --cli "VM_scan_results.csv" --output "C:/Reports"

# Get help and examples
python main.py --info
```

### AWS Deployment
```bash
# Deploy to AWS ECS Fargate
aws cloudformation create-stack \
  --stack-name poam-tool-prod \
  --template-body file://aws-deploy/cloudformation-template.yaml \
  --capabilities CAPABILITY_IAM

# See AWS_DEPLOYMENT_GUIDE.md for full instructions
```

## 📊 Input Requirements

### Qualys CSV Format
The tool expects Qualys Host Detection CSV exports with these columns (flexible column naming):
- **QID**: Qualys vulnerability ID
- **Title**: Vulnerability title/name
- **Severity**: Critical/High/Moderate/Low (or numeric 1-5)
- **Asset Name**: Hostname or asset identifier
- **Asset IPV4**: IP address
- **CVE**: CVE identifier (optional)
- **CVE-Description**: Detailed vulnerability description (optional)
- **First Detected**: Initial detection date
- **Last Detected**: Most recent detection date
- **Results**: Technical details (optional)
- **Solution**: Remediation guidance (optional)

### Header Detection
- Headers can be on any row within the first 15 lines
- Tool automatically detects the correct header row
- Handles extra columns and missing optional columns gracefully

## 📈 Output Structure

### Excel Report Format
The generated Excel file contains two worksheets:

#### 1. POA&M Summary
- **Finding Identifier**: FECCI-001-2024 format
- **Control Family/ID**: Mapped to NIST controls (primarily SI-2)
- **Vulnerability Name**: Application group name
- **Finding Description**: Consolidated description with counts
- **Risk Level**: Highest severity in the group (color-coded)
- **SLA Due Dates**: Calculated based on severity
- **Asset/Vulnerability Counts**: Summary statistics
- **Mitigation**: Remediation guidance

#### 2. Asset Detail
- Individual vulnerability instances
- Asset-level breakdown
- Detailed tracking for audit purposes

### Application Grouping Examples
| Original Findings | Grouped Result |
|------------------|----------------|
| 50+ Chrome vulnerabilities | "Google Chrome Browser - Multiple Vulnerabilities" |
| 30+ Adobe Reader issues | "Adobe Acrobat/Reader - Multiple Vulnerabilities" |
| 25+ Windows patches | "Microsoft Windows OS - Multiple Vulnerabilities" |
| 15+ Java updates | "Java Runtime Environment - Multiple Vulnerabilities" |

## ⚙️ Configuration

### SLA Days by Severity
```python
Critical: 30 days
High: 60 days
Moderate: 90 days
Low: 120 days
```

### Severity Color Mapping
```python
Critical: Red (#FF0000)
High: Orange (#FFA500)
Moderate: Yellow (#FFFF00)
Low: Green (#00FF00)
```

### Application Groups
The tool recognizes 50+ application patterns including:
- **Browsers**: Chrome, Firefox, Edge, Safari, Internet Explorer
- **Office**: Microsoft Office Suite, Adobe Products
- **Databases**: MySQL, PostgreSQL, Oracle, SQL Server
- **Web Servers**: Apache, Nginx, IIS
- **Runtime**: Java, .NET, Python
- **Operating Systems**: Windows, Linux variants
- **Security Software**: Antivirus, endpoint protection

## 🔧 Troubleshooting

### Common Issues

#### "CSV file not found" or "Header detection failed"
- Verify the CSV file path is correct
- Ensure the file contains Qualys vulnerability data
- Check that required columns (QID, Title, Severity) are present

#### "No vulnerabilities to process"
- Verify the CSV contains vulnerability data
- Check if all findings are marked as "Ignored" or "False Positive"
- Ensure the header row is properly detected

#### GUI won't start
- Verify tkinter is available: `python -c "import tkinter"`
- Use CLI mode as fallback: `python main.py --cli <file>`
- Check Python version (3.10+ required)

#### Excel file won't open
- Ensure openpyxl is installed: `pip install openpyxl`
- Check output directory permissions
- Verify sufficient disk space

### Date Parsing Issues
The tool attempts multiple date formats:
- `%Y-%m-%d` (2024-01-15)
- `%m/%d/%Y` (01/15/2024)
- `%d-%b-%Y` (15-Jan-2024)
- `%Y/%m/%d` (2024/01/15)

### Missing Columns
- Tool handles missing optional columns gracefully
- Alternative column names are automatically mapped
- Unknown columns are ignored without errors

## 📁 Project Structure

```
poam-tool/
├── main.py                 # Main entry point
├── requirements.txt        # Python dependencies
├── README.md              # This file
├── core/                  # Core processing modules
│   ├── __init__.py
│   ├── config.py          # Configuration and constants
│   └── original_processor.py  # CSV processing and Excel generation
├── gui/                   # GUI interface
│   ├── __init__.py
│   └── main_window.py     # Tkinter GUI implementation
└── reports/               # Output directory (auto-created)
```

## 🧪 Testing

### Basic Functionality Test
```bash
# Test CLI mode with sample data
python main.py --cli "sample_qualys_export.csv"

# Test GUI mode
python main.py
```

### Validation Checklist
- [ ] Header detection works with various CSV formats
- [ ] Application grouping reduces finding count significantly
- [ ] Excel output has proper formatting and colors
- [ ] SLA due dates are calculated correctly
- [ ] Both GUI and CLI modes function properly

## 🤝 Contributing

### Enhancement Ideas
- Additional application group patterns
- Custom grouping rules via configuration file
- Integration with other vulnerability scanners
- Advanced filtering and reporting options
- API integration for automated processing

### Code Style
- Follow PEP 8 Python style guidelines
- Add type hints for new functions
- Include docstrings for public methods
- Maintain backward compatibility

## 📄 License

This tool is provided as-is for educational and professional use. Please ensure compliance with your organization's security and data handling policies when processing vulnerability data.

## 🆘 Support

For issues, questions, or enhancement requests:
1. Check the troubleshooting section above
2. Review the configuration options
3. Test with sample data to isolate issues
4. Document steps to reproduce any problems

---

## 📚 Documentation

- **[QUICK_START.md](QUICK_START.md)** - Get started in 5 minutes
- **[AWS_DEPLOYMENT_GUIDE.md](AWS_DEPLOYMENT_GUIDE.md)** - Complete AWS deployment guide
- **[IMPLEMENTATION_SUMMARY_NOV4_2025.md](IMPLEMENTATION_SUMMARY_NOV4_2025.md)** - v2.0 features and changes
- **[RISK_ACCEPTANCE_IMPLEMENTATION.md](RISK_ACCEPTANCE_IMPLEMENTATION.md)** - Risk acceptance feature guide

---

**Version**: 2.0.0  
**Release Date**: November 4, 2025  
**Major Updates**: Web application, AWS deployment, enhanced grouping, risk acceptance tracking

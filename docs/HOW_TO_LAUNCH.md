# 🚀 How to Launch POA&M Tool

## Quick Start - Choose Your Platform:

### 🖥️ **Mac Users**
**Option 1: Terminal Command File (Recommended)**
- Double-click `Launch POA&M Tool.command`
- Opens Terminal and launches the app

**Option 2: Python Launcher**
- Double-click `launcher.py`
- Or run: `python3 launcher.py`

**Option 3: Shell Script**
- Double-click `launch_poam.sh`
- Or run: `./launch_poam.sh`

### 🪟 **Windows Users**
**Option 1: Batch File (Recommended)**
- Double-click `Launch POA&M Tool.bat`
- Works like any Windows program

**Option 2: Python Launcher**
- Double-click `launcher.py`
- Or run: `python launcher.py`

### 🐧 **Linux Users**
- Run: `python3 launcher.py`
- Or make executable: `chmod +x launcher.py && ./launcher.py`

---

## ✨ Features of the Launcher

- **🔍 Auto-detects** your Python installation
- **📦 Finds virtual environment** automatically  
- **✅ Checks dependencies** before launching
- **🛡️ Cross-platform** - works everywhere
- **🎨 Beautiful banner** and status messages

---

## 🔧 Troubleshooting

**If the launcher doesn't work:**

1. **Check Python Installation**
   ```bash
   python3 --version  # Should be 3.10+
   ```

2. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Manual Launch**
   ```bash
   python3 main.py
   ```

---

## 📂 What Gets Launched

The launcher automatically starts the **Interactive POA&M App** (`gui/app.py`) which provides:
- 📊 CSV import and processing
- 🎯 Real-time vulnerability analysis  
- 📈 Excel report generation
- 🔍 Advanced filtering and search
- 💾 Auto-save functionality

---

**Need help?** Check `README.md` for full documentation.

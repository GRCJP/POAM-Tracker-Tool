# PowerShell script to create a fancy desktop shortcut
$WshShell = New-Object -comObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut("$env:USERPROFILE\Desktop\🛡️ POA&M Vulnerability Tool.lnk")
$Shortcut.TargetPath = "python.exe"
$Shortcut.Arguments = "main.py"
$Shortcut.WorkingDirectory = "C:\Users\jperez.ctr\Desktop\poam-tool"
$Shortcut.Description = "FECCI POA&M Vulnerability Scan Tool - Convert Qualys CSV to Excel POA&M Reports"
$Shortcut.WindowStyle = 1
# Try to set a security-themed icon (Windows built-in)
$Shortcut.IconLocation = "shell32.dll,48"  # Shield icon
$Shortcut.Save()

Write-Host "✅ Desktop shortcut created: 🛡️ POA&M Vulnerability Tool"
Write-Host "📍 Location: Desktop"
Write-Host "🎯 Double-click to launch the POA&M tool GUI"

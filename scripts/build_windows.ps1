param(
  [switch]$NoIcon
)

$ErrorActionPreference = 'Stop'

Write-Host "==> POA&M Packaging: Windows (.exe)" -ForegroundColor Cyan

# Paths
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Split-Path -Parent $RepoRoot  # move up from scripts/
Set-Location $RepoRoot

$AssetsDir = Join-Path $RepoRoot 'assets'
$IconPath = Join-Path $AssetsDir 'grc_shield.ico'

# Ensure assets directory exists
if (-not (Test-Path $AssetsDir)) { New-Item -ItemType Directory -Path $AssetsDir | Out-Null }

# If a PNG/JPG icon was provided by the user, convert it to ICO
if (-not $NoIcon -and -not (Test-Path $IconPath)) {
  $pngCandidates = @('poam','poam_icon','app_icon','logo','grc_poam','grc_shield','icon','shield') |
    ForEach-Object { @("$_.png","$_.jpg","$_.jpeg") } |
    ForEach-Object { Join-Path $AssetsDir $_ }
  $imgPath = $pngCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
  if (-not $imgPath) {
    $any = Get-ChildItem -Path $AssetsDir -Include *.png,*.jpg,*.jpeg -File -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($any) { $imgPath = $any.FullName }
  }
  if ($imgPath) {
    Write-Host "-> Converting provided image to ICO: $([System.IO.Path]::GetFileName($imgPath))" -ForegroundColor Yellow
    $py = @"
from PIL import Image
from pathlib import Path
src = Path(r"""$imgPath""")
dst = Path(r"""$IconPath""")
img = Image.open(src).convert('RGBA')
# square-crop to center if not square
w,h = img.size
if w != h:
    if w > h:
        x = (w-h)//2
        img = img.crop((x,0,x+h,h))
    else:
        y = (h-w)//2
        img = img.crop((0,y,w,y+w))
sizes = [(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)]
img.save(dst, format='ICO', sizes=sizes)
print('Icon written:', dst)
"@
    try { $py | python - } catch { Write-Warning "Failed to convert image to ICO. Pillow may be missing." }
  }
}

# Try to generate a simple shield-like icon if one doesn't exist and NoIcon not set
if (-not $NoIcon -and -not (Test-Path $IconPath)) {
  Write-Host "-> Generating placeholder GRC shield icon..." -ForegroundColor Yellow
  $py = @"
from PIL import Image, ImageDraw, ImageFont
import os

# 256x256 RGBA
img = Image.new('RGBA', (256,256), (34,45,65,255))  # dark blue bg

# Draw a shield
draw = ImageDraw.Draw(img)
# Outer shield
draw.polygon([(128,20),(220,80),(200,210),(128,240),(56,210),(36,80)], fill=(255,255,255,32), outline=(173,216,230,255))
# Inner shield
draw.polygon([(128,40),(205,90),(188,200),(128,224),(68,200),(51,90)], fill=(66,135,245,200), outline=(255,255,255,180))

# GRC label
try:
    # Use a default font; size adjusted
    font = ImageFont.load_default()
    # White rounded rect behind text
    draw.rounded_rectangle((86,110,170,140), radius=10, fill=(255,255,255,210))
    draw.text((99,116), 'GRC', fill=(34,45,65,255), font=font)
except Exception:
    pass

# Save ICO with multiple sizes
sizes = [(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)]
img.save(r"""$IconPath""", format='ICO', sizes=sizes)
print('Icon generated:', r"""$IconPath""")
"@
  try {
    $py | python -
  } catch {
    Write-Warning "Could not generate icon (Pillow likely not installed). Proceeding without custom icon."
  }
}

# Ensure pyinstaller is available
$pyi = (python -m pip show pyinstaller 2>$null)
if (-not $pyi) {
  Write-Host "-> Installing PyInstaller..." -ForegroundColor Yellow
  python -m pip install --upgrade pip
  python -m pip install pyinstaller
}

# Clean previous builds
if (Test-Path "$RepoRoot\build") { Remove-Item -Recurse -Force "$RepoRoot\build" }
if (Test-Path "$RepoRoot\dist") { Remove-Item -Recurse -Force "$RepoRoot\dist" }

# Common PyInstaller args
$iconArg = if ((Test-Path $IconPath) -and -not $NoIcon) { "--icon `"$IconPath`"" } else { "" }
$addData = "--add-data `"assets;assets`""

Write-Host "-> Building Interactive App (default)" -ForegroundColor Cyan
python -m PyInstaller --noconfirm --windowed $iconArg $addData --name "POAM-Interactive" gui\app.py

Write-Host "-> Building Legacy GUI" -ForegroundColor Cyan
python -m PyInstaller --noconfirm --windowed $iconArg $addData --name "POAM-Report" gui\legacy_entry.py

# Create Desktop shortcuts
$desktop = [Environment]::GetFolderPath('Desktop')
$WScriptShell = New-Object -ComObject WScript.Shell

function New-Shortcut($target, $shortcutPath, $icon="") {
  $shortcut = $WScriptShell.CreateShortcut($shortcutPath)
  $shortcut.TargetPath = $target
  if ($icon -ne "") { $shortcut.IconLocation = $icon }
  $shortcut.WorkingDirectory = (Split-Path -Parent $target)
  $shortcut.Save()
}

$interactiveExe = Join-Path $RepoRoot 'dist/POAM-Interactive/POAM-Interactive.exe'
$legacyExe = Join-Path $RepoRoot 'dist/POAM-Report/POAM-Report.exe'

if (Test-Path $interactiveExe) {
  $sc1 = Join-Path $desktop 'POAM Interactive.lnk'
  New-Shortcut -target $interactiveExe -shortcutPath $sc1 -icon $interactiveExe
  Write-Host "Shortcut created: $sc1" -ForegroundColor Green
}
if (Test-Path $legacyExe) {
  $sc2 = Join-Path $desktop 'POAM Report (Legacy).lnk'
  New-Shortcut -target $legacyExe -shortcutPath $sc2 -icon $legacyExe
  Write-Host "Shortcut created: $sc2" -ForegroundColor Green
}

Write-Host "==> Build complete. Exes in dist/." -ForegroundColor Cyan

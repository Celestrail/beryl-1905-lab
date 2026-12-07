$scrcpy = 'C:\Users\__USER__\AppData\Local\Microsoft\WinGet\Packages\Genymobile.scrcpy_Microsoft.Winget.Source_8wekyb3d8bbwe\scrcpy-win64-v4.1\scrcpy.exe'
if (-not (Test-Path -LiteralPath $scrcpy)) { $scrcpy = (Get-Command scrcpy.exe -ErrorAction SilentlyContinue).Source }

$help = & $scrcpy --help 2>&1
# Grab sections that mention specific key options, version, and versioned flags
$lines = $help -split "`n"
# Print all option lines (starting with -- or :) that mention keyboard/mouse/no-video/kill
$lines | Where-Object {
  $_ -match '^\s*--(no-video|no-audio|kill-adb|keyboard|mouse|key-|version|input|orientation|screen|no-control|window-title)' -or
  ($_.Trim().StartsWith('---') -and $lines[$lines.IndexOf($_)+1] -match 'keyboard|mouse')
} | Select-Object -First 60

Write-Host "=== scrcpy version line ==="
$lines | Select-String -Pattern 'scrcpy 4\.' | Select-Object -First 2


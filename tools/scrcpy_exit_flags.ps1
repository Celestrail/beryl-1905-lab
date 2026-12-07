$scrcpy = 'C:\Users\__USER__\AppData\Local\Microsoft\WinGet\Packages\Genymobile.scrcpy_Microsoft.Winget.Source_8wekyb3d8bbwe\scrcpy-win64-v4.1\scrcpy.exe'
if (-not (Test-Path -LiteralPath $scrcpy)) { $scrcpy = (Get-Command scrcpy.exe -ErrorAction SilentlyContinue).Source }

$help = & $scrcpy --help 2>&1
# Look specifically for any exit/terminate/q/kbd-binding flags
$help -split "`n" | Where-Object {
  $_ -match 'exit|terminate|quit|close|keyboard-layout|keybinding|key-map|keymap|set-key|stop|--version' -and $_.Trim() -match '^-'
} | Select-Object -First 30

Write-Host "=== Full --help, lines containing 'Esc' or 'key' in option position ==="
$help -split "`n" | Where-Object {
  $_.Trim() -match '^\s*--' -and $_ -match 'key|Esc|ctrl|alt|bind'
} | Select-Object -First 30


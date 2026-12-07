$scrcpy = 'C:\Users\__USER__\AppData\Local\Microsoft\WinGet\Packages\Genymobile.scrcpy_Microsoft.Winget.Source_8wekyb3d8bbwe\scrcpy-win64-v4.1\scrcpy.exe'
if (-not (Test-Path -LiteralPath $scrcpy)) { $scrcpy = (Get-Command scrcpy.exe -ErrorAction SilentlyContinue).Source }

$help = & $scrcpy --help 2>&1
$lines = $help -split "`n"
foreach ($flag in @('--shortcut-mod','--raw-key-events','--no-key-repeat','--mouse-bind','--keyboard','--mouse')) {
  Write-Host "`n===== $flag =====" -ForegroundColor Cyan
  # find the line that defines it and print next 8 lines
  $i = $lines | Select-String -CaseSensitive -Pattern ("(?m)^\s*" + [regex]::Escape($flag) + "(=|\b)") | Select-Object -First 1
  if ($i) {
    $idx = [array]::IndexOf($lines, $i.Line)
    $lines[($idx)..([Math]::Min($idx+9,$lines.Count-1))]
  } else { Write-Host "not found" }
}


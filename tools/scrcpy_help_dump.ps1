$scrcpy = 'C:\Users\__USER__\AppData\Local\Microsoft\WinGet\Packages\Genymobile.scrcpy_Microsoft.Winget.Source_8wekyb3d8bbwe\scrcpy-win64-v4.1\scrcpy.exe'
if (-not (Test-Path -LiteralPath $scrcpy)) {
  $scrcpy = (Get-Command scrcpy.exe -ErrorAction SilentlyContinue).Source
}
Write-Host "Using: $scrcpy"
$help = & $scrcpy --help 2>&1
$help -split "`n" | Where-Object { $_ -match 'key|mouse|input|uhid|layout|no-video|no-audio|version|scrcpy' } | Select-Object -First 50


$scrcpy = 'C:\Users\__USER__\AppData\Local\Microsoft\WinGet\Packages\Genymobile.scrcpy_Microsoft.Winget.Source_8wekyb3d8bbwe\scrcpy-win64-v4.1\scrcpy.exe'
if (-not (Test-Path -LiteralPath $scrcpy)) { $scrcpy = (Get-Command scrcpy.exe -ErrorAction SilentlyContinue).Source }

$help = & $scrcpy --help 2>&1
$lines = $help -split "`n"

# Find the full description blocks for: --no-video, --no-control, --no-window, --always-on-top, --shortcut-mod, --keyboard, --mouse
foreach ($flag in @('--no-video','--no-control','--no-window','--always-on-top','--shortcut-mod','--keyboard=mode','--mouse=mode','--no-key-repeat','--raw-key-events','--otg','--keyboard-layout')) {
    $idx = $lines | Select-String -CaseSensitive -Pattern ("(?m)^\s*" + [regex]::Escape($flag) + "(?![a-zA-Z-])") | Select-Object -First 1
    if ($idx) {
        $i = [array]::IndexOf($lines, $idx.Line)
        Write-Host "`n===== $flag =====" -ForegroundColor Cyan
        $lines[($i)..([Math]::Min($i+12, $lines.Count-1))] | Where-Object { $_ -ne '' } | ForEach-Object { Write-Host "  $_" }
    }
}


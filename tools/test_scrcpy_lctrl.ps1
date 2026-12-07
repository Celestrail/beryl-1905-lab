$ErrorActionPreference = 'Stop'
$adb = 'C:\Program Files\ADB\platform-tools\adb.exe'
$scrcpy = 'C:\Users\__USER__\AppData\Local\Microsoft\WinGet\Packages\Genymobile.scrcpy_Microsoft.Winget.Source_8wekyb3d8bbwe\scrcpy-win64-v4.1\scrcpy.exe'
& $adb connect '10.253.94.2:5555' 2>&1 | Out-Null

# Launch scrcpy with the new flag set, capture only the first 3s of output
$p = Start-Process -FilePath $scrcpy -ArgumentList @(
    '-s','10.253.94.2:5555','--no-video','--no-audio',
    '--keyboard=uhid','--mouse=uhid',
    '--shortcut-mod=lctrl',
    '--kill-adb-on-close'
) -RedirectStandardOutput '__NOVEL_DIR__\tools\scrcpy_test_out.txt' -RedirectStandardError '__NOVEL_DIR__\tools\scrcpy_test_err.txt' -PassThru -NoNewWindow

Start-Sleep -Seconds 3

$alive = -not $p.HasExited
$err = Get-Content '__NOVEL_DIR__\tools\scrcpy_test_err.txt' -ErrorAction SilentlyContinue
$hasFlagError = $err -match 'ERROR|Specific to|unknown'
Write-Host "scrcpy still alive after 3s: $alive"
Write-Host "--- stderr (first 20 lines) ---"
$err | Select-Object -First 20
if ($hasFlagError) {
    Write-Host "`nFLAG PROBLEM: $err" -ForegroundColor Red
} else {
    Write-Host "`nNo flag errors detected. --shortcut-mod=lctrl is accepted." -ForegroundColor Green
}

# Clean up
if ($alive) {
    Write-Host "Stopping test scrcpy instance..."
    Stop-Process -Id $p.Id -Force
}
Remove-Item '__NOVEL_DIR__\tools\scrcpy_test_out.txt','__NOVEL_DIR__\tools\scrcpy_test_err.txt' -ErrorAction SilentlyContinue


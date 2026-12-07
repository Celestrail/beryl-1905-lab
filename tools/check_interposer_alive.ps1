$ErrorActionPreference = 'Continue'
$py  = '__NOVEL_DIR__\tools\dex_capture.py'
$out = '__NOVEL_DIR__\tools\cap_out.txt'
$err = '__NOVEL_DIR__\tools\cap_err.txt'

# Stop any running interposer first.
python $py -stop 2>&1 | Out-Null
Start-Sleep -Milliseconds 400
if (Test-Path $out) { Remove-Item $out }
if (Test-Path $err) { Remove-Item $err }

# Start it and check if it survives.
$p = Start-Process -FilePath 'python' -ArgumentList "`"$py`"" `
    -RedirectStandardOutput $out -RedirectStandardError $err `
    -PassThru -NoNewWindow
Start-Sleep -Seconds 5

Write-Host "=== Does the interposer survive 5 seconds? ===" -ForegroundColor Cyan
if ($p.HasExited) {
    Write-Host "EXITED after 5s (code $($p.ExitCode)). This is the 'loads then disappears' bug." -ForegroundColor Red
} else {
    Write-Host "STILL RUNNING (PID $($p.Id)). It did NOT disappear from a normal launch." -ForegroundColor Green
}

Write-Host "`n=== stderr ===" -ForegroundColor Cyan
Get-Content $err -ErrorAction SilentlyContinue | Select-Object -Last 25 | ForEach-Object { Write-Host "  $_" }
Write-Host "`n=== stdout ===" -ForegroundColor Cyan
Get-Content $out -ErrorAction SilentlyContinue | Select-Object -Last 15 | ForEach-Object { Write-Host "  $_" }

# Leave it running so the user can test F1 live.
if (-not $p.HasExited) {
    Write-Host "`nInterposer left running (PID $($p.Id)). Press F1 to test." -ForegroundColor Yellow
}


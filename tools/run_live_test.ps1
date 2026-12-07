$ErrorActionPreference = 'Stop'
# Clear the old log and stop any running interposer.
& '__NOVEL_DIR__\tools\dex_capture.py' -stop | Out-Null
Start-Sleep -Milliseconds 400
$logfile = '__NOVEL_DIR__\tools\dex_capture.log'
if (Test-Path -LiteralPath $logfile) { Remove-Item -LiteralPath $logfile -Force }

# Start the interposer again (background).
$interposer = Start-Process -FilePath 'python' `
    -ArgumentList '__NOVEL_DIR__\tools\dex_capture.py' `
    -PassThru -NoNewWindow
Start-Sleep -Seconds 2

Write-Host "Interposer started (PID $($_.Id))." -ForegroundColor Cyan
Write-Host "Now: press F1 once, then type 'h','i','e' on your keyboard."
Write-Host "Press F1 again when done, then come back."
Write-Host "I'll wait ~30s for you, then dump the log." -ForegroundColor Yellow
Start-Sleep -Seconds 30

Write-Host "`n=== LOG (from the interposer's shared log file) ===" -ForegroundColor Cyan
if (Test-Path -LiteralPath $logfile) {
    Get-Content -LiteralPath $logfile
} else {
    Write-Host "(log file not written)"
}

# Leave the interposer running so you can test it live.
Write-Host "`nInterposer is still running. Use Ctrl+Q (while CAPTURE=ON) or 'DeX Capture Stop' from Start Menu to quit it." -ForegroundColor Green


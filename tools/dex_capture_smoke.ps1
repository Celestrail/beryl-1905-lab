$ErrorActionPreference = 'Stop'
$py = '__NOVEL_DIR__\tools\dex_capture.py'

# 1) Syntax check
python -c "import ast; ast.parse(open(r'$py').read()); print('PY SYNTAX OK')"

# 2) Smoke test: launch the interposer, press F13 to toggle ON, type 'a'
#    (should be swallowed + forwarded to phone), press F13 to toggle OFF,
#    type 'a' again (should reach Windows normally). We can't easily
#    verify the forward from here, but we can confirm the process starts
#    and survives.
Write-Host "`n=== Launching interposer (3s) ==="
$p = Start-Process -FilePath 'python' -ArgumentList "`"$py`"" `
    -RedirectStandardOutput "__NOVEL_DIR__\tools\dex_capture_test_out.txt" `
    -RedirectStandardError "__NOVEL_DIR__\tools\dex_capture_test_err.txt" `
    -PassThru -NoNewWindow

Start-Sleep -Seconds 3

$alive = -not $p.HasExited
Write-Host "Interposer still alive: $alive"

$stdout = Get-Content "__NOVEL_DIR__\tools\dex_capture_test_out.txt" -ErrorAction SilentlyContinue
$stderr = Get-Content "__NOVEL_DIR__\tools\dex_capture_test_err.txt" -ErrorAction SilentlyContinue

Write-Host "`n=== stdout ===" -ForegroundColor Cyan
$stdout
Write-Host "`n=== stderr (first 10) ===" -ForegroundColor Cyan
$stderr | Select-Object -First 10

if ($alive) {
    Write-Host "`nStopping test interposer..." -ForegroundColor Yellow
    Stop-Process -Id $p.Id -Force
}
Remove-Item "__NOVEL_DIR__\tools\dex_capture_test_out.txt" -ErrorAction SilentlyContinue
Remove-Item "__NOVEL_DIR__\tools\dex_capture_test_err.txt" -ErrorAction SilentlyContinue


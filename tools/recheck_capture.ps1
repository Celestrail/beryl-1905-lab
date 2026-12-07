$ErrorActionPreference = 'Stop'
$py = '__NOVEL_DIR__\tools\dex_capture.py'
python -c "import ast; ast.parse(open(r'$py').read()); print('PY SYNTAX OK')"

Write-Host "`n=== Toggle config ==="
Select-String -Path $py -Pattern 'TOGGLE_KEYS|TOGGLE_SCANS|is_toggle' | ForEach-Object { Write-Host "  L$($_.LineNumber): $($_.Line.Trim())" }

Write-Host "`n=== Smoke test (3s) ==="
$p = Start-Process -FilePath 'python' -ArgumentList "`"$py`"" `
    -RedirectStandardOutput "__NOVEL_DIR__\tools\dex_out.txt" `
    -RedirectStandardError "__NOVEL_DIR__\tools\dex_err.txt" `
    -PassThru -NoNewWindow
Start-Sleep -Seconds 3
$alive = -not $p.HasExited
Write-Host "alive: $alive"
(Get-Content "__NOVEL_DIR__\tools\dex_out.txt" -ErrorAction SilentlyContinue) | Where-Object { $_ } | ForEach-Object { Write-Host "  $_" }
if ($alive) { Stop-Process -Id $p.Id -Force }
Remove-Item "__NOVEL_DIR__\tools\dex_out.txt","__NOVEL_DIR__\tools\dex_err.txt" -ErrorAction SilentlyContinue


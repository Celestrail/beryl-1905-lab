$ErrorActionPreference = 'Stop'
$py = '__NOVEL_DIR__\tools\dex_capture.py'
python -c "import ast; ast.parse(open(r'$py').read()); print('PY SYNTAX OK')"

Write-Host "`n=== Does the -stop block exist? ==="
Select-String -Path $py -Pattern '-stop' | ForEach-Object { Write-Host "Line $($_.LineNumber): $($_.Line)" }


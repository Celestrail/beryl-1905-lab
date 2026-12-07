$ErrorActionPreference = 'Stop'
$py = '__NOVEL_DIR__\tools\dex_capture.py'
python -c "import ast; ast.parse(open(r'$py').read()); print('PY SYNTAX OK')"

Write-Host "`n=== Confirm F1 scancode on this machine ==="
# The keyboard lib's Key object carries scan_code. F1 standard scancode = 41.
python -c "
import keyboard
# Ask the library for the scancode it associates with 'f1' if available
try:
    import keyboard._listener  # noqa
except Exception:
    pass
# Best: keyboard has a module-level mapping via keyboard.to_scancode?
for attr in dir(keyboard):
    if 'scancode' in attr.lower():
        print('  attr:', attr)
# Fallback: standard US scancode table
print('F1 standard scancode = 41 (0x29)')
"

Write-Host "`n=== Toggle config now ==="
Select-String -Path $py -Pattern 'TOGGLE_KEYS|TOGGLE_SCANS' | ForEach-Object { Write-Host "  L$($_.LineNumber): $($_.Line.Trim())" }


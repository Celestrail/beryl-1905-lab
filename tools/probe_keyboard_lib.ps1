$ErrorActionPreference = 'Stop'
Write-Host "=== keyboard / pynput versions ==="
python -c "import keyboard, pynput; print('keyboard', keyboard.__version__ if hasattr(keyboard,'__version__') else '(no attr)'); print('pynput', pynput.__version__)"

Write-Host "`n=== Does keyboard.hook support the suppress parameter? ==="
python -c "
import inspect, keyboard
sig = inspect.signature(keyboard.hook)
print('keyboard.hook signature:', sig)
print('has suppress:', 'suppress' in sig.parameters)
"

Write-Host "`n=== How does the lib block a key (does it check return value or only suppress=True)? ==="
python -c "
import inspect, keyboard
src = inspect.getsource(keyboard)
import re
# Find the hook() def
m = re.search(r'def hook\(.*?\n(.*?)(?=\ndef |\n    \Z)', src, re.S)
# Just grep for 'suppress' usage
for i, line in enumerate(src.splitlines()):
    if 'suppress' in line and ('hook' in line or 'return' in line or 'if' in line):
        print(f'  {i}: {line.strip()}')
"

$ErrorActionPreference = 'Stop'
$py = '__NOVEL_DIR__\tools\dex_capture.py'

# 1) Syntax check
python -c "import py_compile; py_compile.compile(r'$py', doraise=True); print('SYNTAX OK')"

# 2) Confirm the module-level keycode_for() resolves F1 and a few letters
python -c "
import importlib.util, sys
spec = importlib.util.spec_from_file_location('dex', r'$py')
m = importlib.util.module_from_spec(spec)
sys.modules['dex'] = m
spec.loader.exec_module(m)
print('F1 name ->', m.keycode_for('f1', 41))
print('a name  ->', m.keycode_for('a', None))
print('enter   ->', m.keycode_for('enter', None))
print('unknown ->', m.keycode_for('zzz', None))
"


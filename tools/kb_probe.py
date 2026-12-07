import keyboard as kb
# The keyboard lib keeps a list `kb._scancodes`? No.
# It has a module-level dict `kb._key_to_scancode` and `kb._scancode_to_key`?
# Inspect actual attributes.
print('keyboard module attributes containing "scancode":')
for a in dir(kb):
    if 'scancode' in a.lower():
        print('  ', a)
print()
# Look for the Windows scancode list
import re
import inspect
src = inspect.getsource(kb)
# Find the per-OS scancode mapping. On Windows it's a dict of layout
# scancodes. Search for the line that defines scancode 42.
for m in re.finditer(r'\b42\b', src):
    s = src[max(0,m.start()-30):m.end()+30]
    print('ctx42:', repr(s))
    print('---')

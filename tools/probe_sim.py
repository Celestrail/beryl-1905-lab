import time, os, sys

# Run alongside the interposer: log every event the *keyboard* lib sees,
# with timestamps, so we can confirm the simulated press actually fires
# and only once.
import keyboard

counter = {'n': 0}
with open(r'__NOVEL_DIR__\tools\probe_events.txt','a') as f:
    pass

events = []
def on_event(e):
    events.append((time.time(), e.name, e.event_type))

keyboard.hook(on_event)

# Simulate: F1 once, wait, then h/i/e, then F1 once.
time.sleep(1.0)
keyboard.press('f1'); keyboard.release('f1')
time.sleep(1.0)
keyboard.press('h'); keyboard.release('h'); time.sleep(0.4)
keyboard.press('i'); keyboard.release('i'); time.sleep(0.4)
keyboard.press('e'); keyboard.release('e'); time.sleep(0.4)
time.sleep(1.0)
keyboard.press('f1'); keyboard.release('f1')
time.sleep(1.0)

with open(r'__NOVEL_DIR__\tools\probe_events.txt','w') as f:
    for t, name, etype in events:
        f.write(f'{t:.2f}  {name:12s}  {etype}\n')

# Count events
from collections import Counter
c = Counter((n, e) for _, n, e in events)
print('--- event counts ---')
for k, v in c.items():
    print(f'  {k[0]:12s} {k[1]:10s}  x{v}')
print(f'total events: {len(events)}')


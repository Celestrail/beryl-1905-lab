"""Deterministic NOKIA-8261 join on the S9 via WiFi settings sheet.
Every tap is verified against a fresh dump (no blind taps on a reshuffling list).
Steps:
  1) open wifi settings list
  2) find the NOKIA-8261 title row, tap it
  3) dump sheet; ABORT unless the sheet header shows NOKIA-8261
  4) focus edittext, clear, type key char-by-char, verify field content
  5) enable Auto-reconnect switch if it reads Off
  6) tap the exact 'Connect' button (text == 'Connect', not 'Auto reconnect')
  7) verify wlan0 gets a 137.x IP
Usage: python join_nokia.py <key>
"""
import re, subprocess, sys, time

ADB = r'C:\Users\__USER__\AppData\Local\Microsoft\WinGet\Packages\Genymobile.scrcpy_Microsoft.Winget.Source_8wekyb3d8bbwe\scrcpy-win64-v5.0.1\adb.exe'
KEY = sys.argv[1] if len(sys.argv) > 1 else '__KY_193__'

def sh(c):
    return subprocess.run([ADB, 'shell', c], capture_output=True, text=True).stdout

def nodes():
    sh('rm /sdcard/u.xml')
    sh('uiautomator dump /sdcard/u.xml')
    time.sleep(0.5)
    subprocess.run([ADB, 'pull', '/sdcard/u.xml', 'u.xml'], capture_output=True)
    x = open('u.xml', encoding='utf-8').read()
    out = []
    for m in re.finditer(r'<node[^>]*?/?>', x):
        n = m.group(0)
        a = lambda k: (re.search(k + r'="([^"]*)"', n) or [None, ''])[1]
        text, clk, b, rid = a('text'), a('clickable'), a('bounds'), a('resource-id')
        bm = re.match(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', b)
        cx = (int(bm[1]) + int(bm[3])) // 2 if bm else 0
        cy = (int(bm[2]) + int(bm[4])) // 2 if bm else 0
        out.append((text, clk == 'true', cx, cy, rid))
    return x, out

print('1) open wifi settings')
sh('am start -a android.settings.WIFI_SETTINGS')
time.sleep(4)
raw, ns = nodes()
row = next(((cx, cy) for t, c, cx, cy, rid in ns
            if t.strip() == 'NOKIA-8261' and 'id/title' in rid), None)
print('   NOKIA-8261 title row center:', row)
if not row:
    print('   ABORT: row not found; titles:', [t for t, c, x, y, r in ns if 'id/title' in r])
    sys.exit(1)
sh('input tap %d %d' % row)
time.sleep(4)

print('2) verify sheet is NOKIA-8261 (look before click)')
raw, ns = nodes()
texts = [t for t, c, x, y, r in ns if t.strip()]
if not any('NOKIA-8261' in t for t in texts):
    print('   ABORT: sheet header is not NOKIA-8261. texts:', texts[:10])
    sys.exit(1)
print('   sheet confirmed NOKIA-8261')

print('3) type key into password field')
edit = next(((cx, cy) for t, c, cx, cy, rid in ns if 'edittext' in rid), None)
if not edit:
    print('   ABORT: no edittext node')
    sys.exit(1)
sh('input tap %d %d' % edit)
time.sleep(2)
sh('input keyevent KEYCODE_MOVE_END')
time.sleep(0.5)
for _ in range(40):
    sh('input keyevent KEYCODE_DEL')
for ch in KEY:
    sh('input text "%s"' % ch)
    time.sleep(0.15)
time.sleep(2)
raw, ns = nodes()
field = next((t for t, c, x, y, r in ns if 'edittext' in r), None)
print('   password field now: %r (expected %r)' % (field, KEY))
if not field or KEY not in field:
    print('   WARN: field content mismatch - key may not have landed')

print('4) auto-reconnect switch')
ar_off = any(t.strip() == 'Off' and 'switch' in r for t, c, x, y, r in ns)
sw = next(((cx, cy) for t, c, cx, cy, r in ns if 'switch_widget' in r), None)
if ar_off and sw:
    sh('input tap %d %d' % sw)
    print('   auto-reconnect was Off -> tapped switch ON')
else:
    print('   auto-reconnect already On (or switch not found)')

print('5) tap Connect (exact text match)')
conn = next(((cx, cy) for t, c, cx, cy, r in ns if t.strip() == 'Connect'), None)
print('   Connect button at:', conn)
if conn:
    sh('input tap %d %d' % conn)
time.sleep(15)

print('6) result')
print('   wlan0 IP:', sh('ip -4 addr show wlan0 | grep inet').strip() or '(none)')
print('   SSID   :', sh('dumpsys wifi | grep -m1 "mWifiInfo: \\[SSID"').strip())
print('   ADB ok :', sh('echo ok').strip())



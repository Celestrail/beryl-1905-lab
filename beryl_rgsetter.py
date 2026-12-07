"""Find the SETTER for is_rgwSerialNo (bundle URL map + cgi grep), then check 193 UI up-state."""
import os, re, glob, json

base = os.getcwd()
files = [os.path.join(base, "beacon2_main.js")] + glob.glob(os.path.join(base, "out", "chunks", "*.js"))

# 1) every cgi/js name containing 'rgw' or 'serial'
names = set()
for f in files:
    src = open(f, encoding="utf-8", errors="replace").read()
    for m in re.finditer(r'([a-z0-9_]+\.(?:cgi|js)\??[a-z0-9_=&-]*)', src):
        s = m.group(1)
        if re.search(r'rgw|serial|bsgs|root', s, re.I):
            names.add(s)
print("=== cgi/js names with rgw/serial/bsgs/root ===")
for n in sorted(names):
    print("  ", n)

# 2) url-map keys that set serial / root / provider identity
keys = set()
for f in files:
    src = open(f, encoding="utf-8", errors="replace").read()
    for m in re.finditer(r'([a-zA-Z_]{2,40})\s*:\s*"([a-z0-9_.?&=+-]*\.(?:cgi|js))[a-z0-9_.?&=+-]*"', src):
        if re.search(r'rgw|serial|bsgs|root|provider|onboard', m.group(1) + m.group(2), re.I):
            keys.add((m.group(1), m.group(2)))
print("\n=== url-map keys (name -> cgi) matching rgw/serial/root/onboard ===")
for k in sorted(keys):
    print("  ", k[0], "->", k[1])

# 3) the exact set-side call: search for 'rgwSerial' being POSTed (key in payload)
for f in files:
    src = open(f, encoding="utf-8", errors="replace").read()
    for m in re.finditer(r'.{0,160}[Rr]gw[Ss]erial.{0,200}', src):
        seg = m.group(0).replace("\n", " ")
        if any(w in seg for w in ["set", "Set", "POST", "add", "update", "Serial=", "serialNo="]):
            print("\n=== possible SET context (%s) ===" % os.path.basename(f))
            print("  ", seg[:380])

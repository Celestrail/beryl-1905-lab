"""Offline: find the is_rgwSerialNo value (pre-reset backup) + the UI endpoint/payload that SETS it.
Grep beacon2_main.js, the 16 live chunks, capabilities.json, hidden surface dumps."""
import os, re, json, glob

base = os.getcwd()
# 1) current value in the backup
bk = os.path.join(base, "out", "beryl_onbd", "193_pre_reset_backup.json")
if os.path.exists(bk):
    t = open(bk, encoding="utf-8", errors="replace").read()
    for m in re.finditer(r'"is_rgwSerialNo"\s*:\s*.{0,200}?(?=,"[a-zA-Z"|\])', t):
        print("backup is_rgwSerialNo context:")
        print("  ", m.group(0)[:300].replace("\n", " "))

# 2) UI-side: where does the bundle reference rgwSerialNo?
files = [os.path.join(base, "beacon2_main.js")] + glob.glob(os.path.join(base, "out", "chunks", "*.js"))
pat = re.compile(r".{0,200}rgwSerialNo.{0,260}")
found = set()
for f in files:
    try:
        src = open(f, encoding="utf-8", errors="replace").read()
    except Exception:
        continue
    for m in pat.finditer(src):
        key = m.group(0)[:80]
        if key in found:
            continue
        found.add(key)
        print("\n-- %s --" % os.path.basename(f))
        print(m.group(0).replace("\n", " ")[:460])
        if len(found) > 12:
            break
    if len(found) > 12:
        break

# 3) cgi names in capabilities / hidden dumps that look like the setter
for fn in ["out/capabilities.json", "out/beacon_hidden_surface.json", "out/beacon_hidden_payloads.json", "out/mesh_records.json"]:
    p = os.path.join(base, fn)
    if not os.path.exists(p):
        continue
    t = open(p, encoding="utf-8", errors="replace").read()
    for m in re.finditer(r'"([a-z0-9_?&=.-]*\.(?:cgi|js))[^"]*"', t):
        s = m.group(1)
        if re.search(r"rgw|serial|onboard|bsgs|provider|mesh", s, re.I):
            print("%s: %s" % (fn, s))
    for m in re.finditer(r'rgwSerialNo[^,}]{0,120}', t, re.I):
        print("%s raw: %s" % (fn, m.group(0)[:150]))
print("GREP DONE")

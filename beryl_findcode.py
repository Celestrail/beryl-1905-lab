"""Offline: hunt 193's own EasyMesh/BSGS network-access code / PIN / PSK / provisioning value
in the saved dumps. This is 'the code' the user keeps saying is missing. Bounded file greps only."""
import os, re, json, glob

base = os.getcwd()
files = []
for pattern in ["out/beryl_onbd/193_pre_reset_backup.json",
                "out/capabilities.json",
                "out/beacon_hidden_surface.json",
                "out/beacon_hidden_payloads.json",
                "out/mesh_records.json"]:
    p = os.path.join(base, pattern)
    if os.path.exists(p):
        files.append(p)
files += glob.glob(os.path.join(base, "out", "**", "*.json"), recursive=True)
files = sorted(set(files))
print("scanning %d files" % len(files))

# keys / markers that would hold the code
KEYS = re.compile(
    r'(?i)([\"\u0027]?\b[A-Za-z0-9_]{0,24}('
    r'networkcode|network_code|meshcode|mesh_code|joincode|join_code|accesscode|access_code|'
    r'wpspin|wps_pin|wpscode|pin|psk|passphrase|provision|provisioning|bsgs|rgwcode|'
    r'onboard|onboarding|securitycode|netcode|easycode|paircode|pairingcode|pincode'
    r')[A-Za-z0-9_]{0,20}\b[:\s\"\'\=]*)')

hits = {}
for f in files:
    try:
        txt = open(f, encoding="utf-8", errors="replace").read()
    except Exception:
        continue
    for m in KEYS.finditer(txt):
        key = m.group(1).strip("\"'\u0027 ").lower()
        # grab a short value window after the key
        win = txt[m.end():m.end()+80].strip()
        # pull a likely value: 4-8 digit code, or a word, or a hex
        val = re.search(r'([\"\u0027]?)([\dA-Za-z]{4,16})\1', win)
        hits.setdefault(key, set())
        if val:
            hits[key].add(val.group(2))
        elif len(win) < 40:
            hits[key].add(win[:40])

# print the most promising (codes, not huge blobs)
print("\n=== code-bearing keys found (value samples) ===")
interesting = []
for k in sorted(hits):
    vals = sorted(hits[k])
    # keep keys that look code-ish OR have short discrete values
    if any(c in k for c in ["code","pin","psk","wps","provision","netcode","pair","join","mesh"]) or len(vals) < 8:
        interesting.append((k, vals[:6]))
for k, v in interesting:
    print("   %-28s = %s" % (k, v))

# Also: directly look for BSGS / provisioning code fields in the pre-reset 193 backup
print("\n=== 193_pre_reset_backup.json: provisioning/BSGS/mesh fields (raw) ===")
p = os.path.join(base, "out", "beryl_onbd", "193_pre_reset_backup.json")
if os.path.exists(p):
    txt = open(p, encoding="utf-8", errors="replace").read()
    for m in re.finditer(r'(?i)[\"\u0027][a-z_]*(bsgs|provision|networkcode|join|mesh|wps|pin|psk)[a-z_]*[\"\u0027]\s*:\s*[^,\}\]\n]{0,60}', txt):
        print("   ", m.group(0)[:120])
else:
    print("   (193_pre_reset_backup.json not present)")
print("DONE")

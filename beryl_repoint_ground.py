"""Grounded: (1) ANY writer for is_rgwSerialNo in bundle+chunks, (2) BSGS prekey/PIN/PIN-like
values in 193's pre-reset backup, (3) Beryl i1905d UCI security/PIN/prekey knobs."""
import os, re, glob, json, sys

base = os.getcwd()
sys.path.insert(0, base)

print("===== (1) writers for is_rgwSerialNo =====")
files = [os.path.join(base, "beacon2_main.js")] + glob.glob(os.path.join(base, "out", "chunks", "*.js"))
set_ctx = []
for f in files:
    src = open(f, encoding="utf-8", errors="replace").read()
    nm = os.path.basename(f)
    for m in re.finditer(r"is_rgwSerialNo|rgwSerialNo|setRgwSerial|RGWSERIAL", src, re.I):
        ctx = src[max(0, m.start()-200):m.end()+250].replace("\n", " ")
        # only interesting if it's being SET (assignment / api.request / cgi param)
        if re.search(r"=\s*|request\(|cgi\?.*=|POST", ctx):
            set_ctx.append((nm, ctx))
for nm, ctx in set_ctx[:10]:
    print("  [%s] %s" % (nm, ctx[:360]))
if not set_ctx:
    print("  NONE FOUND - is_rgwSerialNo is read-only in the UI bundle")

print("\n===== (2) BSGS prekey/PIN candidates in 193 pre-reset backup =====")
bk = os.path.join(base, "out", "beryl_onbd", "193_pre_reset_backup.json")
if os.path.exists(bk):
    t = open(bk, encoding="utf-8", errors="replace").read()
    keys = re.compile(r'"([a-zA-Z_]*(prekey|pre_key|pin|psk|key|code|secret|token|bsgs|provision|serial|operator)[a-zA-Z_]*)"\s*:\s*("[^"]*"|\[[^\]]{0,120}\]|[^,}\]\n]+)', re.I)
    seen = set()
    for m in keys.finditer(t):
        k, v = m.group(1).lower(), m.group(2)
        if k in seen:
            continue
        seen.add(k)
        print("  %-32s = %s" % (k, v[:90]))
else:
    print("  (backup missing)")

print("\n===== (3) Beryl i1905d/gl-mesh UCI security/PIN/prekey knobs =====")
from beryl_ssh import BerylSSH
b = BerylSSH()
rc, out, err = b.run("uci show i1905d 2>/dev/null | head -40; echo ---GL-MESH---; uci show gl-mesh 2>/dev/null | head -40; "
                     "echo ---PRPL---; uci show prplmesh | grep -iE 'pin|prekey|security|wpa|psk|cert' | head -20", timeout=30)
print(out.strip() or "(no uci)")
# any i1905d config file with security
rc, out, err = b.run("ls /etc/config/ | grep -iE 'i1905|mpc|ieee'; cat /etc/config/i1905d 2>/dev/null | head -30", timeout=20)
print(out.strip() or "(no i1905d uci file - defaults in binary)")
b.close()
print("\nDONE")

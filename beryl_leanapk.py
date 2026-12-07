"""LEAN: can Beryl's apk uplink fetch mesh packages? (no large transfers)
[1] apk repos configured + apk update (its own uplink)
[2] search i1905d / prplmesh / beerocks in all reachable repos
[3] if found: apk add (a few MB) + start i1905d/controller; else report what's missing
     and we fall back to the 4.5MB prebuilt prplmesh apk from PC (tiny transfer)
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def q(c, t=90, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL: %s" % str(ex)[:50]
            time.sleep(6)

print("== [1] apk repos ==")
print("world size:", q("apk world | wc -l"))
print("repos:", q("cat /etc/apk/repositories 2>/dev/null") or "(no /etc/apk/repositories)")
print("apk update:", q("apk update 2>&1 | tail -4", t=240)[:300])

print("\n== [2] mesh packages reachable? ==")
for pat in ["i1905", "prpl", "beerock", "onf"]:
    r = q("apk search '%s' 2>/dev/null | head -8" % pat, t=120)
    print("%-8s -> %s" % (pat, (r or "(none)")[:200]))

print("\n== [3] install if present ==")
avail = q("apk search 'i1905d' 'prplmesh' 2>/dev/null | awk '{print $1}' | sort -u | tr '\\n' ' '")
print("candidates:", avail or "(none)")
cands = [c for c in (avail or "").split() if c]
if cands:
    print("apk add:", q("apk add --allow-untrusted %s 2>&1 | tail -12" % " ".join(cands[:6]), t=300)[:900])
    time.sleep(5)
    print("binaries now:", q("ls -la /usr/sbin/i1905d /opt/prplmesh/bin 2>/dev/null | head -8; command -v prplmesh_cli") or "(check)")
else:
    print(">> not in reachable repos -> fall back: PC-side 4.5MB prplmesh apk (small, not hoarding)")
print("\nDONE-LEAPK")

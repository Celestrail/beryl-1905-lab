"""Confirm prplmesh/beerocks/i1905d availability on the open 4.11.2 line, then install+start the
UNGATED ONF mesh stack (per user: 'use prplmesh'). i1905d is required for Nokia i1905 interop.
[1] ALREADY on Beryl? find prplmesh/beerocks/i1905d binaries + /usr/local + apk world
[2] apk repos + search for prplmesh/beerocks/i1905d/gl-mesh/gl-sdk5-mesh
[3] install the available set; start prplmesh + i1905d; check prplmesh_cli status + i1905d RX
[4] if Beryl has no internet for apk -> report (need the hotspot uplink or PC NAT), do NOT force
Minimal state change; reversible (apk del)."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def q(c, t=60, retry=2):
    for a in range(retry+1):
        try:
            b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL: %s" % str(ex)[:45]
            time.sleep(6)

print("== [1] already on Beryl? ==")
print("find prplmesh/beerocks:", q("find / -type f \\( -name 'prplmesh*' -o -name 'beerocks*' \\) 2>/dev/null | grep -av '/proc/' | head -10") or "(none)")
print("find i1905d:", q("find / -type f -name 'i1905d*' 2>/dev/null | grep -av '/proc/' | head -5") or "(none)")
print("find i1905 (beerocks):", q("find / -type f -name '*i1905*' 2>/dev/null | grep -av '/proc/' | head -5") or "(none)")
print("apk world mesh/prpl/beerock/i1905:", q("apk world 2>/dev/null | grep -aiE 'prpl|beerock|i1905|mesh' | tr '\\n' ' ") or "(none in world)")

print("\n== [2] apk repos + search ==")
print("apk:", q("command -v apk && apk version 2>/dev/null | head -1"))
print("repos:", q("cat /etc/apk/repositories 2>/dev/null | head -8") or q("apk repository 2>/dev/null | head -8") or "(no repo file)")
up = q("apk update 2>&1 | tail -4", t=180)
print("apk update:", up[:300])
print("search prpl:", q("apk search prpl 2>/dev/null | head -8") or "(none)")
print("search beerock:", q("apk search beerock 2>/dev/null | head -8") or "(none)")
print("search i1905:", q("apk search i1905 2>/dev/null | head -8") or "(none)")
print("search gl-mesh/sdk5:", q("apk search 'gl-mesh' 'gl-sdk5' 2>/dev/null | head -8") or "(none)")

print("\n== [3] internet for apk? ==")
print("default route:", q("ip route 2>/dev/null | grep -a default | head -1") or "(NO route)")
print("ext reach:", q("echo > /dev/tcp/1.1.1.1/443 2>/dev/null && echo ok || echo no"))

print("\n== [4] DECISION + install ==")
have_i1905d = bool(q("test -f /usr/sbin/i1905d && echo y") or q("test -f /usr/bin/i1905d && echo y"))
have_prpl = bool(q("test -f /usr/bin/prplmesh_cli && echo y"))
print("have i1905d binary: %s | have prplmesh_cli: %s" % (have_i1905d, have_prpl))

# figure installable candidates from search
cand = [l.split()[0] for l in (q("apk search 'prpl' 'beerock' 'i1905d' 'i1905' 'gl-mesh' 'gl-sdk5-mesh' 2>/dev/null").splitlines() if True else [])]
avail = sorted(set(l for l in cand if l and not l.startswith("#")))
print("installable apk candidates:", avail or "(NONE found - no GL mesh pkg in this apk repo)")
if avail:
    # prefer the i1905 + prplmesh/beerocks set
    want = [p for p in avail if any(k in p for k in ("i1905","prpl","beerock","gl-mesh","gl-sdk5"))]
    print("installing:", " ".join(want))
    r = q("apk add --no-lock %s 2>&1 | tail -20" % " ".join(want), t=300)
    print(r[:1200])
    time.sleep(8)
    # start whatever came up
    print("start:", q("for s in gl-mesh i1905d prplmesh beerocks; do test -x /etc/init.d/$s && /etc/init.d/$s start 2>&1 | head -2; done", t=90)[:300])
    time.sleep(15)
    print("post-install ubus gl-mesh:", q("ubus list 2>/dev/null | grep -ac gl-mesh"),
          "| i1905d ubus:", q("ubus list 2>/dev/null | grep -ac i1905d"),
          "| prplmesh:", q("command -v prplmesh_cli >/dev/null 2>&1 && echo have || echo no"))
else:
    print(">>> NO GL mesh package in this apk repo. Options: (a) enable the correct GL apk repo (need its URL - check gl-cloud / GL site for this open line),")
    print("    (b) Beryl needs internet first (hotspot uplink sta1 or PC NAT), then re-check. prplmesh NOT installed.")
print("\nDONE-PRPL")

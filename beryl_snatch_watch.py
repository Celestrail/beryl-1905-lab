"""8-min Beryl-side snatch watch for 193: i1905d 0x0007/0x0008 from ac:8f:a9,
autoconfig-to-193, conn_map entry, 3rd wpslist entry, 193 lease on Beryl.
Early-exit on any adoption signal."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G
ssh = BerylSSH()

def run1(cmd, t=20):
    r = ssh.run(cmd, timeout=t)
    s = r[0] if isinstance(r, tuple) else r
    if isinstance(s, int):
        return str(s)
    return (s or "").strip()

sid = G.login("root", "__GLPW__")
def wps_count():
    global sid
    for _ in range(2):
        try:
            wps = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
            wl = (wps.get("result") or {}).get("wpslist") if isinstance(wps, dict) else None
            return (len(wl) if wl else 0), wl
        except Exception:
            sid = G.login("root", "__GLPW__")
    return -1, None

base_frames = run1("grep -ac 'ac:8f:a9' /var/log/i1905d.log")
print("baseline: 193 i1905d frames=%s | Beryl leases 193: %s" % (base_frames or "0", run1("cat /tmp/dhcp.leases 2>/dev/null | grep -c '8f:a9'") or "0"))

for i in range(16):
    time.sleep(30)
    cnt = run1("grep -ac 'ac:8f:a9' /var/log/i1905d.log")
    s7 = run1("grep -a 'ac:8f:a9' /var/log/i1905d.log | grep -c '0x0007'")
    s8 = run1("grep -a 'ac:8f:a9' /var/log/i1905d.log | grep -c '0x0008'")
    last = run1("grep -a 'ac:8f:a9' /var/log/i1905d.log | tail -n 3")
    cm = run1("prplmesh_cli -c conn_map 2>/dev/null | grep -c '8f:a9'")
    nwl, wl = wps_count()
    leases = run1("cat /tmp/dhcp.leases 2>/dev/null | grep '8f:a9'")
    print("[%3ds] 193 frames=%s (07=%s 08=%s) conn_map=%s wps=%s lease=%s"
          % (i * 30 + 30, cnt, s7, s8, cm or "0", nwl, (leases or "-")[:55]))
    if last:
        print("   latest: " + last[:300].replace("\n", " | "))
    if (cm and cm not in ("0", "")) or (isinstance(nwl, int) and nwl > 2) or s8 not in ("", "0", None):
        print("\nSNATCHED! wpslist now: %s" % wl)
        print(run1("prplmesh_cli -c conn_map 2>/dev/null | grep -A6 '8f:a9'")[:900])
        break
    if cnt and int(cnt or 0) > int(base_frames or 0):
        print("\n193 STARTED SPEAKING 1905 to Beryl:")
        print(last[:900])
print("DONE")


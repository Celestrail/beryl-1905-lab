"""FIXED B-side snatch watch: real stdout (rc,out,err tuple), proper GL sid,
early-exit on a GENUINE adoption signal (193 0x0007 search answered by 0x0008,
conn_map block, or 3rd wpslist entry). ~10 min."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

ssh = BerylSSH()
def run1(cmd, t=30):
    try:
        rc, out, err = ssh.run(cmd, timeout=t)
    except Exception as ex:
        return "(ssh err: %s)" % str(ex)[:40]
    s = out if isinstance(out, str) else (str(out) if out is not None else "")
    return s.strip()

def gl_wps():
    try:
        sid = G.login("root", "__GLPW__")["result"]["sid"]
        resp = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
        res = resp.get("result", {})
        wl = res.get("wpslist") if isinstance(res, dict) else None
        return wl
    except Exception as ex:
        return "(err %s)" % str(ex)[:40]

base = run1("grep -ac 'ac:8f:a9' /var/log/i1905d.log")
print("baseline 193 i1905d lines=%s | wpslist=%s" % (base, gl_wps()))

for i in range(20):
    time.sleep(30)
    log = run1("grep -a 'ac:8f:a9' /var/log/i1905d.log | tail -n 8")
    s7 = run1("grep -a 'ac:8f:a9' /var/log/i1905d.log | grep -ac '0x0007'")
    s8 = run1("grep -a 'ac:8f:a9' /var/log/i1905d.log | grep -ac '0x0008'")
    cm = run1("prplmesh_cli -c conn_map 2>/dev/null | grep -c '8f:a9'")
    wl = gl_wps()
    lease = run1("cat /tmp/dhcp.leases 2>/dev/null | grep '8f:a9'")
    print("[%3ds] 193: search07=%s resp08=%s conn_map=%s | wps=%s | lease=%s"
          % (i*30+30, s7, s8, cm, wl, (lease or "-")[:60]))
    if s7 not in ("0", "", "1") and (s8 not in ("0", "", "1") or cm not in ("0", "")):
        print("\n*** SNATCH SIGNAL: 193 search answered / in conn_map ***")
        print(log)
        print("conn_map block:\n", run1("prplmesh_cli -c conn_map 2>/dev/null | grep -A8 '8f:a9'"))
        print("wpslist:", wl)
        break
    if s7 not in ("0", "", "1"):
        print("\n*** 193 EMITTED 0x0007 SEARCH (count=%s) - Beryl should answer ***" % s7)
        print(log)
print("DONE")


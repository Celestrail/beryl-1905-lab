"""Beryl-side-only watch: does 193 (Device[3]) finally light up radios/clients in conn_map?
Also track whether Beryl's autoconfig pushes stop (config settled) or continue (still trying).
~5 min. No 193 UI dependency (UI is dark now)."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH

b = BerylSSH()
def snap():
    rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A9 'ac:8f:a9'", timeout=25)
    block = out.strip() or "(bare)"
    nr = block.count("RADIO[")
    nc = block.count("CLIENT[")
    nssid = block.count("Jim")
    return nr, nc, nssid, block

rc, _, _ = b.run("grep -c 'AP_AUTOCONFIGURATION_RESPONSE.*ac:8f:a9' /var/log/i1905d.log", timeout=15)
prevcount = 0

print("T0:", snap()[0], "radios | clients", snap()[1], "| Jim-VAPs", snap()[2])
last = None
t0 = time.time()
while time.time() - t0 < 300:
    time.sleep(30)
    nr, nc, nssid, block = snap()
    # is autoconfig still flowing?
    rc, out, _ = b.run("grep -c 'AP_AUTOCONFIGURATION_RESPONSE.*ac:8f:a9' /var/log/i1905d.log 2>/dev/null", timeout=15)
    cur = out.strip() or "0"
    line = "radios=%d clients=%d jim=%d autoconf_total=%s" % (nr, nc, nssid, cur)
    if line != last:
        print("[%s] %s" % (time.strftime("%H:%M:%S"), line))
        last = line
    if nr >= 2:
        print(">>> 193 RADIOS SYNCED TO BERYL — 3-node mesh complete")
        print(block[:400])
        break
b.close()
print("WATCH DONE")

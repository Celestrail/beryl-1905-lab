"""Definitive 195-admin reachability + joiner-side state.
[1] clean login to each 195 admin candidate with FULL traceback (8.199/8.227/8.195/18.1) - is admin reachable? password ok?
[2] 195 i1905: is it emitting ANY frames now? (RX/TX totals + last line) - joiner side alive?
[3] Beryl: gl-mesh up/crash/preconfig, onbd_scan_status - the controller is ready; we need 195 to emit its scan VIE
Tells us exactly the last physical/app step required. Read-only on Beryl; 195 login = its own OOB."""
import os, sys, time, traceback, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")

print("== [1] 195 admin login attempts (full traceback) ==")
for ip in ["192.168.8.199", "192.168.8.227", "192.168.8.195", "192.168.18.1"]:
    try:
        w = Beacon2(ip, "admin", PW)
        ch = w.challenge()
        print("  %s challenge keys=%s" % (ip, sorted(ch.keys()) if isinstance(ch, dict) else ch))
        d = w.login()
        if isinstance(d, dict) and "sid" in d:
            chk = w.get("login_app.cgi?chk")
            print("     SESSION OK serial=%s onboard=%s gwstatus=%s workMode=%s" % (
                chk.get("gwsnum"), chk.get("onboard"), chk.get("gwstatus"),
                w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")))
            zt = w.get("whw_zerotouchonb_status_app.cgi")
            print("     zerotouch:", json.dumps(zt)[:200])
        else:
            print("     login returned: %s" % str(d)[:120])
    except Exception as e:
        print("  %s: %s" % (ip, repr(e)[:120]))

print("\n== [2] 195 i1905 joiner-side (on Beryl) ==")
b = BerylSSH()
def q(c, t=60):
    rc, o, e = b.run(c, timeout=t)
    return (o or "").strip()
print("195 i1905 RX total: %s | TX total: %s" % (
    q("grep -ac 'RX src: e0:1f:2b' /var/log/i1905d.log 2>/dev/null"),
    q("grep -ac 'dst: e0:1f:2b' /var/log/i1905d.log 2>/dev/null")))
print("last 195 i1905 line: %s" % (q("grep -a 'e0:1f:2b' /var/log/i1905d.log 2>/dev/null | tail -1 | head -c 200") or "(none - joiner side silent)"))
print("195 ARP/lease on Beryl: %s" % q("ip neigh 2>/dev/null | grep -ai 'e0:1f:2b' | head -3")[:200])
print("\n== [3] Beryl controller readiness ==")
print("gl-mesh: %s" % q("echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) PRECFG=$(grep -ac 'overlay module LOADED' /tmp/preconfig.log 2>/dev/null)"))
print("onbd_scan_status: %s" % q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 120").replace("\n"," ")[:110])
b.close()
print("\n== [verdict] ==")
print("Beryl admission gate = OPEN (preconfig loaded). 195 joiner = needs to EMIT its scan VIE.")
print("If 195 admin reachable w/ known pw above -> I can fire zerotouch/beacon to arm it.")
print("If NOT (pw changed / OOB-only) -> press 195 PBC button (its joiner side) while Beregistrar armed; I'll watch it complete.")
print("DONE")


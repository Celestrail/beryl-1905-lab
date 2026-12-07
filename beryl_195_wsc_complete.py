"""195 FIX - complete the WSC/PBC handoff (the missing last step):
[1] enumerate the WPS ubus object's real methods (X_PRPLWARE-COM_Agent.WPS + gl-mesh enable_wps)
[2] ARM Beryl's registrar: enable_wps PBC on eth1 (195's cable side) + AMX WPS start
[3] watch ~4 min: Beryl TX 0x0009/0x000c -> 195, i1905d RX 195 WSC M1, gl-mesh
    on_pairing_success / 'add nodes success', prplmesh agent stability, GL topology
[4] if RPC arm fails: print the manual fallback (press 195's PBC button now)
"""
import os, sys, json, time, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=60):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(err: %s)" % str(e)[:40]

print("== [1] WPS method discovery (read-only) ==")
# wrong-method calls reveal the object's method list
print(bsh("ubus call 'X_PRPLWARE-COM_Agent.WPS' __bad__ 2>&1 | head -15"))
print(bsh("ubus call gl-mesh enable_wps '{}' 2>&1 | head -6"))
print(bsh("ubus call gl-mesh get_wps_status '{}' 2>&1 | head -25"))

print("\n== [2] ARM Beryl registrar (eth1 = 195's cable) ==")
armed = False
# gl-mesh enable_wps: {"type":String,"dst":String}
for dst in ("eth1", "ra0", "rax0"):
    r = bsh("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"%s\"}' 2>&1 | head -6" % dst, t=15)
    print("  enable_wps pbc@%s -> %s" % (dst, r.replace("\n", " ")[:160]))
    if "error" not in r.lower() or "result" in r.lower():
        armed = True
# AMX WPS object (controller-side)
for m in ("start", "wps_start", "start_pbc", "get_status"):
    r = bsh("ubus call 'X_PRPLWARE-COM_Agent.WPS' %s 2>&1 | head -4" % m, t=12)
    print("  AMX WPS %s -> %s" % (m, r.replace("\n", " ")[:140]))
print("armed:", armed)

print("\n== [3] watch WSC handshake + GL completion (~4 min) ==")
mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
mk_g = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
mk_p = int(bsh("wc -l < /tmp/beerocks/logs/beerocks_controller.log 2>/dev/null") or 0)
saw_wsc = False
saw_success = False
for i in range(24):
    time.sleep(10)
    wsc = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -aE '0x0009|0x000c' | tail -4" % mk_i, t=14)
    gl = bsh("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'add nodes|on_pairing|PRECONFIG|candidate' | tail -4" % mk_g, t=14)
    uds = bsh("awk 'NR>+%d' /tmp/beerocks/logs/beerocks_controller.log 2>/dev/null | grep -aciE 'UDS socket disconnected'" % mk_p, t=14)
    line = "[%2ds]" % (10 * (i + 1))
    if wsc:
        saw_wsc = True
        line += " WSC: " + wsc.replace("\n", " | ")[:240]
    if gl:
        line += " GL: " + gl.replace("\n", " | ")[:180]
    if uds and uds != "0" and i % 3 == 0:
        line += " uds_disconnects_since_start=%s" % uds
    print(line)
    mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or mk_i)
    mk_g = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or mk_g)
    mk_p = int(bsh("wc -l < /tmp/beerocks/logs/beerocks_controller.log 2>/dev/null") or mk_p)
    if "add nodes success" in gl:
        saw_success = True
        break
if saw_wsc:
    print("\n>>> WSC EXCHANGE ACTIVE - handshake running")
else:
    print("\n!! no 0x0009/0x000c frames - registrar arm didn't take; FALLBACK: press 195's PBC button now, "
          "then re-run this script's watcher section")

print("\n== [4] final state ==")
print("-- GL topology (195 as node?) --")
print(bsh("ubus call gl-mesh status 2>/dev/null | head -c 200"))
topo = bsh("ubus call gl-mesh get_topology 2>/dev/null | head -c 800")
print(topo)
print("-- 195 OOB view --")
try:
    import requests, urllib3
    urllib3.disable_warnings()
    r = requests.get("https://192.168.18.1/login_app.cgi?chk", verify=False, timeout=8,
                     headers={"User-Agent": "Dalvik/2.1.0"})
    j = r.json()
    print("chk: onboard=%s gwstatus=%s" % (j.get("onboard"), j.get("gwstatus")))
except Exception as e:
    print("18.1 unreachable:", str(e)[:60])
b.close()
print("\nDONE (wsc=%s success=%s)" % (saw_wsc, saw_success))

"""195 FIX final step: arm Beryl's WSC registrar (RPC if possible), then watch for
the PBC-triggered WSC handshake (0x0009) + GL add-nodes completion.
[1] enumerate X_PRPLWARE-COM_Agent.WPS + gl-mesh enable_wps semantics (read-only)
[2] arm Beryl WPS via RPC (if a clean method exists)
[3] watcher (~4 min): i1905d 0x0009 RX/TX, gl-mesh add-node lines, prplmesh agents,
    195 OOB ?chk gwstatus/workMode flip
Prints the exact button sequence for the user at the end."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=40):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(err: %s)" % str(e)[:40]

print("== [1] WPS object surface (read-only) ==")
print("-- X_PRPLWARE-COM_Agent.WPS methods --")
print(bsh("ubus call 'X_PRPLWARE-COM_Agent.WPS' 2>&1 | head -20"))
print(bsh("ubus list 2>/dev/null | grep -ai wps"))
print("-- gl-mesh enable_wps (what args?) --")
print(bsh("ubus call gl-mesh enable_wps '{}' 2>&1 | head -5"))
print(bsh("ubus call gl-mesh get_wps_status 2>&1 | head -20"))

print("\n== [2] arm Beryl WSC registrar ==")
armed = False
# try plausible arms (each is a no-op-ish if rejected)
for args in ("{\"type\":\"pbc\",\"dst\":\"ra0\"}", "{\"type\":\"wps\",\"dst\":\"ap\"}",
             "{\"type\":\"pbc\",\"dst\":\"all\"}"):
    r = bsh("ubus call gl-mesh enable_wps %s 2>&1 | head -4" % args, t=15)
    print("  enable_wps %s -> %s" % (args, r[:150].replace("\n", " ")))
# the AMX WPS object on the controller side
r = bsh("ubus call 'X_PRPLWARE-COM_Agent.WPS' start 2>&1 | head -3", t=15)
print("  AMX WPS start ->", r[:150])
print("(press Beryl's physical WPS button as fallback - the watcher covers both)")

print("\n== [3] watcher: WSC handshake + GL completion (~4 min) ==")
mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
mk_g = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
for i in range(24):
    time.sleep(10)
    wsc = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -aE '0x0009|WSC' | tail -3" % mk_i, t=14)
    gl = bsh("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'add nodes|adding agent|on_pairing|wps' | tail -3" % mk_g, t=14)
    line = "[%2ds]" % (10 * (i + 1))
    if wsc:
        line += " WSC: " + wsc.replace("\n", " | ")[:220]
    if gl:
        line += " GL: " + gl.replace("\n", " | ")[:180]
    print(line)
    if wsc:
        print("   >>> WSC FRAMES IN FLIGHT - handshake active")
    mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or mk_i)
    mk_g = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or mk_g)
    if "add nodes success" in gl:
        print("   >>> GL LAYER COMPLETED")
        break

print("\n== [4] post-watcher state ==")
print(bsh("timeout 10 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1 | head -c 250"))
print("195 OOB ?chk:", end=" ")
try:
    import requests, urllib3
    urllib3.disable_warnings()
    r = requests.get("https://192.168.18.1/login_app.cgi?chk", verify=False, timeout=8,
                     headers={"User-Agent": "Dalvik/2.1.0"})
    j = r.json()
    print("onboard=%s gwstatus=%s gwsnum=%s" % (j.get("onboard"), j.get("gwstatus"), j.get("gwsnum")))
except Exception as e:
    print("(unreachable: %s)" % str(e)[:60])
print("-- i1905d: last WSC/0x0008/0x000a lines --")
print(bsh("grep -aE '0x0009|0x0008|0x000a' /var/log/i1905d.log | tail -6"))

b.close()
print("""
BUTTON SEQUENCE (do this NOW, within the armed window):
  1) Beryl: press its physical WPS button (top/side of GL-MT3000) - arms the registrar.
  2) 195:   press its PBC/WPS button within ~30s.
Then run beryl_195_wsc_watch.py (or re-run this script's watcher) and I'll confirm
GL-layer completion + 195 online in the web view.
""")

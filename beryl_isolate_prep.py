"""Prep the 195-isolation + Beryl-root-snatch: (1) find a real 'disable/isolate an agent radio' primitive
on Beryl (gl-mesh ubus / prplmesh / ubus wifi objects), (2) re-read 193 live self-state, (3) confirm 193's
L2 path. BOUNDED, read-only except locating commands. No destructive action yet.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
b = BerylSSH()
def run(label, cmd, timeout=25):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s ====" % label)
    print(out.strip()[:1000] or "(empty)")
    print()

# 1) Isolation primitive candidates (read-only discovery)
run("gl-mesh ubus object methods",
    "ubus call gl-mesh 2>&1 | grep -iE 'method|:' | head -30")
run("any agent-disable/radio-off in ODLs",
    "grep -rhoiE 'method [A-Za-z_]+|disable|radio_off|ap_disable|set_ap|remove_agent|isolate' /opt/prplmesh/config/controller/odl/ 2>/dev/null | sort -u | head -30")
run("193 L2 path (direct vs via-195): which Beryl switch port",
    "bridge fdb show 2>/dev/null | grep -iE 'ac:8f:a9|e0:1f:2b'; echo ---; "
    "ip -o link | grep -iE 'eth|lan' | head; echo ---; cat /sys/class/net/eth1/address 2>/dev/null")

b.close()

# 2) 193 live self-state (UI may be back after the reboot)
print("==== 193 live self-state ====")
ui = False
for host in ["192.168.18.1", "192.168.8.193"]:
    try:
        n = Beacon2(host, "admin", PASS)
        if n.login():
            st = n.get("mesh_status_web_app.cgi")
            print("193@%s root_info=%s beacons=%s" % (host, st.get("root_info"), st.get("beacon_detail")))
            try:
                print("193 workMode:", n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
            except Exception:
                pass
            ui = True
            break
    except Exception:
        pass
if not ui:
    print("193 UI still dark on .18.1/.8.193 (adopted-like state)")
print("DONE")


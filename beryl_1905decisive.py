"""DECISIVE: does 193 EVER emit a 1905.1 (0x893a) frame? + its current workMode + Beryl radio state.
If 193 emits 0x893a -> it IS a 1905 participant and Beryl just needs time/a nudge.
If 0x893a is zero -> 193's 1905 agent is OFF; that's the real thing to enable; PC-spoof is moot.
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
b = BerylSSH()
def run(l, c, t=45):
    rc, out, err = b.run(c, timeout=t)
    print("==== %s ====" % l)
    print(out.strip()[:1200] or "(empty)")
    print()

# 1) 1905 frames WITH 193 as source, 15s (the definitive test)
run("1905 frames from 193 (15s)",
    "timeout 15 tcpdump -i eth1 -e -s 96 'ether proto 0x893a and ether src MAC_17' 2>/dev/null "
    "| tee /tmp/c193.txt | head -12; echo \"193-1905-frame-count: $(grep -c 893a /tmp/c193.txt 2>/dev/null)\"")

# 2) total 1905 traffic from any of the three (sanity: is 1905 flowing at all)
run("all 1905 (10s) src breakdown",
    "timeout 10 tcpdump -i eth1 -e -s 32 'ether proto 0x893a' 2>/dev/null | grep -oE '^[^ ]+' | sort | uniq -c | sort -rn | head")

b.close()

# 3) 193 current workMode + radio self-state (UI may be back)
print("==== 193 self-state now ====")
hit=False
for host in ["192.168.18.1","192.168.8.193"]:
    try:
        n=Beacon2(host,"admin",PASS)
        if n.login():
            print(host, "workMode:", n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
            try:
                st=n.get("mesh_status_web_app.cgi"); print("   root_info:", st.get("root_info"), "beacons:", st.get("beacon_detail"))
            except Exception: pass
            hit=True; break
    except Exception: pass
if not hit:
    print("193 UI dark on .18.1/.8.193")
print("DONE")



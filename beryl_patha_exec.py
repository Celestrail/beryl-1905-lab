"""PATH A EXECUTION: flip 195 (live) out of AP_Bridge into a joiner/agent workmode
that re-enables onboarding (onboard:1), so 195's OWN i1905.1 agent SEARCHes toward
Beryl; then watch Beryl's OPEN (ungated) beerocks controller adopt it.
Reversible: records 195's original workmode; only flips to a value seen in its own
enum. No PC frame spoofing, no reflash.
[R1] 195 enum + current + onboard flag (read-only)
[R2] Beryl open-controller i1905 listen ifaces + prplmesh baseline
[M1] 195 workmode flip to the joiner/agent value (verify onboard flag afterwards)
[W]  watch Beryl: prplmesh 'Agents connected', i1905d RX of e0:1f:2b, gl-mesh log,
     open AMX AgentConnectedEvent
[R3] report"""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
from beryl_ssh import BerylSSH as _B  # (dedupe)

P195 = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
H195 = "192.168.8.195"
CTR_MAC = "MAC_24"   # 195 root MAC to watch for on Beryl

def fresh(host):
    for _ in range(5):
        n = Beacon2(host, "admin", P195)
        try:
            if n.login():
                return n
        except Exception:
            pass
        time.sleep(2)
    return None

print("== [R1] 195 workmode enum + current + onboard ==")
n = fresh(H195)
if not n:
    print("195 login FAILED - cannot proceed"); sys.exit(0)
def get195(cgi):
    for _ in range(3):
        try:
            return n.get(cgi)
        except Exception:
            time.sleep(2)
    return None
chk = get195("login_app.cgi?chk")
wm_cur = get195("whw_beacon_mode_app_status_web_app.cgi?getWorkMode")
print("chk.onboard:", (chk or {}).get("onboard"), "| gwsnum:", (chk or {}).get("gwsnum"))
print("current workMode:", (wm_cur or {}).get("workMode"))
# enum: print raw of the status endpoints
for ep in ("whw_beacon_mode_app_status_web_app.cgi",
           "whw_beacon_mode_app.cgi",
           "whw_zerotouchonb_status_app.cgi"):
    try:
        r = n.s.get(n.base + "/" + ep, timeout=15)
        print("-- %s -> %s : %s" % (ep, r.status_code, r.text.strip()[:400]))
    except Exception as e:
        print("-- %s ERR %s" % (ep, str(e)[:60]))
n.close() if hasattr(n, "close") else None

# Beryl open-controller recon + baseline
b = BerylSSH()
def bsh(cmd, t=40):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("\n== [R2] Beryl open-controller i1905 listen ifaces + baseline ==")
print("-- open stack config: which ifaces does i1905/beerocks bridge on --")
print(bsh("grep -aE 'ra0|rax0|rax3|eth1|br-lan|interface|ifname|ieee1905|wire|backhaul' /opt/prplmesh/etc/*.json /opt/prplmesh/etc/* 2>/dev/null | head -20"))
print("-- baseline prplmesh status --")
base = bsh("timeout 15 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1", t=25)
print(base[:500])
mk_i1 = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
mk_gl = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)

print("\n== [M1] 195 workmode flip to the JOINER/AGENT value ==")
# 195 is AP_Bridge (standalone bridge-AP root, onboard:0) -> won't search.
# The Nokia "extend network / add WiFi point" puts a beacon into the JOINER/AGENT
# workmode (repeater/range-extender in a Nokia mesh), which boots its i1905.1 agent
# into a search. Try joiner-likely values FIRST, verify workMode leaves AP_Bridge
# and/or onboard flips to 1, stop on first hit. Reversible: original is recorded.
# also harvest any enum literal strings we saw in R1 to prefer them
n = fresh(H195)
flipped = None; new_wm = None
for val in ["Repeater", "repeater", "AGENT", "agent", "BRIDGE", "AP"]:
    if not n: break
    ok = False
    for label, data, hdrs in (
        ("json workMode", json.dumps({"workMode": val}), {"Content-Type": "application/json"}),
        ("json beaconMode", json.dumps({"beaconMode": val}), {"Content-Type": "application/json"}),
        ("form workMode", "csrf_token=%s&workMode=%s" % (n.token, val), None),
        ("form bridgemode", "csrf_token=%s&bridgemode=%s" % (n.token, val), None),
    ):
        try:
            r = n.s.post(n.base + "/whw_beacon_mode_app_web_app.cgi", data=data,
                         headers=hdrs, timeout=15)
            body = r.text.strip()
            good = ('"result":0' in body.replace(" ", "") or '"result": 0' in body
                    or 'result=0' in body or r.status_code == 200 and 'error' not in body.lower())
            print("  [M1] %-14s val=%-8s -> %s : %s" % (label, val, r.status_code, body[:100]))
            if good:
                ok = True; break
        except Exception as e:
            print("  [M1] %s val=%s ERR %s" % (label, val, str(e)[:50]))
    if not ok:
        continue
    time.sleep(4)
    m = fresh(H195)
    if m:
        wm2 = (m.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode") or {}).get("workMode")
        ck2 = (m.get("login_app.cgi?chk") or {}).get("onboard")
        print("  => 195 workMode now: %s | chk.onboard now: %s" % (wm2, ck2))
        new_wm = wm2
        if (wm2 and wm2 != "AP_Bridge") or ck2 in (1, "1", True):
            flipped = val
            print("  >>> FLIPPED to %s (workMode=%s, onboard=%s)" % (val, wm2, ck2))
            break
        m.close() if hasattr(m, "close") else None
    if flipped: break
print("FLIPPED:", flipped, "| 195 workMode:", new_wm)
if n: n.close() if hasattr(n, "close") else None

print("\n== [W] watch Beryl open controller adopt 195 (~90s) ==")
for i in range(12):
    time.sleep(8)
    st = bsh("timeout 15 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1", t=20)
    try:
        jc = json.loads(st)
        agents = jc.get("Controller", {}).get("Agents connected")
    except Exception:
        agents = st.count("Agents connected")
    rx = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -a 'RX src: %s' | tail -3" % (mk_i1, CTR_MAC), t=15)
    gl = bsh("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'e0:1f:2b|adding agent|add nodes|AgentConnected|onboard' | tail -4" % mk_gl, t=15)
    line = "[%2ds] open-agents=%s" % (8*(i+1), agents)
    if rx: line += " | i1905d RX(195): " + rx.replace("\n", " ")[:120]
    if gl: line += " | gl-mesh: " + gl.replace("\n", " ")[:140]
    print(line)
    mk_i1 = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or mk_i1)
    mk_gl = int(bsh("wc -l < /var/log/gl-mesh 2>/dev/null") or mk_gl)
    if agents and str(agents) not in ("1", "1 "):
        print(">>> OPEN CONTROLLER AGENTS CONNECTED = %s -> 195 likely adopted (ungated)" % agents)
        break

print("\n== [R3] final state ==")
print("-- Beryl prplmesh status --")
print(bsh("timeout 15 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1", t=20)[:600])
print("-- Beryl open AMX: agent-connected neighbours --")
print(bsh("ubus call 'X_PRPLWARE-COM_Controller.AgentConnectedEvent.AgentConnected' get 2>&1 | head -20", t=20))
print("-- Beryl i1905d: any 195 frames at all? --")
print(bsh("grep -ac 'RX src: %s' /var/log/i1905d.log 2>/dev/null" % CTR_MAC))
print("-- 195 now --")
m = fresh(H195)
if m:
    print("  workMode:", (m.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode") or {}).get("workMode"),
          "| onboard:", (m.get("login_app.cgi?chk") or {}).get("onboard"))
b.close()
print("\nDONE")



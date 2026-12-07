"""195 GL-layer adopt v3: add_nodes on stable keypair-holding gl-mesh + fresh 195 burst.
Pre-state: 195 unblocked (no nft table), gl-mesh stable since ~23:06, CNTR keypair broadcasting,
whitelist /proc/gl-black_white_list/mesh_node has both beacon MACs.
[1] robust re-arm: enable_wps pbc@all with reconnects; confirm wps field; trigger_onbd_scan
[2] ubus gl-mesh add_nodes maclist=[MAC_24]  (+ ac:8f:a9 193 too? NO - 193 on hold, keep out)
     read result + cntr_add_node log lines
[3] fresh-reset 195 @18.1 (OOB burst ~30-90s post-boot; unblocked now)
[4] 5-min crash-guarded watch: i1905d SEARCH/0x0008, gl-mesh 'adding agent'/'add nodes'/'PRECONFIG-CANDIDATE',
     bad-arg delta -> auto re-block
[5] GL topology hold (2 reads 60s apart) + 195 root_info (should list Beryl a2831544f5fdb6ed)
Fallback documented at end: demote 195 via act=setWorkMode&brEnable=1 (the recovered 193 payload)."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
MAC195 = "MAC_24"

def bsh1(cmd, t=45):
    for k in range(4):
        try:
            b = BerylSSH()
            rc, o, e = b.run(cmd, timeout=t)
            b.close()
            return (o or "").strip()
        except Exception:
            time.sleep(3)
    return "(ssh drops x4)"

def badarg():
    return int(bsh1("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or 0)

print("== [1] re-arm registrar (robust) ==")
print("gl-mesh up:", bsh1("ubus call gl-mesh status 2>&1 | head -c 40")[:40])
for i in range(3):
    r = bsh1("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -3", t=25)
    print("enable_wps #1..: %s" % (r[:100] or "(ok)"))
    if r.startswith("(ssh") and i < 2:
        time.sleep(3); continue
    time.sleep(3)
    wps = bsh1("ubus call gl-mesh status 2>/dev/null | grep -aA8 '\"wps\"' | head -10")
    print("wps field:", wps.replace("\n", " ")[:160])
    if '"active"' in wps or '"prepare"' in wps:
        print(">>> registrar ARMed"); break
print("trigger_onbd_scan:", bsh1("ubus call gl-mesh trigger_onbd_scan '{}' 2>&1 | head -3")[:80])
ba0 = badarg()
print("crash baseline:", ba0)

print("\n== [2] DIRECT GL ADOPT: add_nodes ==")
mk_g = int(bsh1("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
r = bsh1("ubus call gl-mesh add_nodes '{\"maclist\":[\"%s\"]}' 2>&1 | head -6" % MAC195, t=30)
print("add_nodes ->", r or "(empty result)")
time.sleep(6)
print("-- gl-mesh cntr_add_node lines --")
print(bsh1("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'cntr_add|adding agent|add nodes|PRECONFIG' | tail -8" % mk_g) or "(none yet)")

print("\n== [3] fresh-reset 195 (unblocked; burst lands on hot registrar) ==")
w = Beacon2("192.168.18.1", "admin", PW)
if w.login():
    rr = w.s.post(w.base + "/restore_web_app.cgi?restore_glb", data="csrf_token=%s" % w.token,
                   timeout=12, allow_redirects=False)
    print("195 reset -> %d %s" % (rr.status_code, rr.text.strip()[:80]))
else:
    print("18.1 login FAIL - abort"); sys.exit(0)

print("\n== [4] 5-min crash-guarded watch ==")
mk_i = int(bsh1("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
mk_g2 = int(bsh1("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
add_ok = False
for i in range(30):
    time.sleep(10)
    rx = bsh1("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -aE 'RX src: %s' | grep -aoE 'type: 0x[0-9a-f]{4} [A-Z_]+' | sort | uniq -c" % (mk_i, MAC195), t=15)
    gl = bsh1("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'adding agent|add nodes|cntr_add|PRECONFIG-CANDIDATE' | tail -3" % mk_g2, t=15)
    ba = badarg()
    line = "[%2ds]" % (10 * (i + 1))
    if rx: line += " RX195: " + rx.replace("\n", " | ")[:200]
    if gl: line += " GL: " + gl.replace("\n", " | ")[:200]
    if ba > ba0:
        print(line + "  !! gl-mesh CRASH +%d -> RE-BLOCKING 195" % (ba - ba0))
        bsh1("nft add table inet gl_195block 2>/dev/null; "
             "nft add chain inet gl_195block filter_input '{ type filter hook input priority 0 '}' 2>/dev/null; "
             "nft add rule inet gl_195block filter_input ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; "
             "nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority 0 '}' 2>/dev/null; "
             "nft add rule inet gl_195block filter_fwd ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; echo re-blocked")
        break
    if rx or gl:
        print(line)
    if "add nodes success" in gl:
        add_ok = True
        print(">>> GL 'add nodes success' CONFIRMED")
        break
    mk_i = int(bsh1("wc -l < /var/log/i1905d.log 2>/dev/null") or mk_i)
    mk_g2 = int(bsh1("wc -l < /var/log/gl-mesh 2>/dev/null") or mk_g2)

print("\n== [5] hold check ==")
t1 = bsh1("ubus call gl-mesh get_topology 2>/dev/null | head -c 700")
print("GL topology now:", t1[:500] or "(empty)")
time.sleep(60)
t2 = bsh1("ubus call gl-mesh get_topology 2>/dev/null | head -c 700")
print("195 still a node 60s later:", ("e0:1f:2b" in t2) or ("E0:1F:2B" in t2.upper()))
print("open controller:", bsh1("timeout 12 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1 | head -c 200"))
# 195 self-view
try:
    s = Beacon2("192.168.18.1", "admin", PW)
    if s.login():
        ms = s.get("mesh_status_web_app.cgi")
        print("195 root_info:", json.dumps(ms.get("root_info"))[:260])
        print("195 workMode:", s.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
except Exception as e:
    print("195 web:", str(e)[:70])
print("crash delta: %d -> %d" % (ba0, badarg()))
print("\nFALLBACK (if add_nodes refused): demote 195 via recovered 193 payload")
print("  POST whw_beacon_mode_app_web_app.cgi  body: csrf_token=<tok>&act=setWorkMode&brEnable=1")
print("  (my attempts omitted act=setWorkMode -> reason:6). That puts 195 in AP_Bridge joiner,")
print("  then press 195 PBC button for the WSC M1 -> Beregistrar completes pairing.")
print("DONE")



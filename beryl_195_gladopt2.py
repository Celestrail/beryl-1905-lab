"""195 GL-adopt v2: gl-mesh was DOWN when add_nodes fired. Recover stably, then adopt.
[0] gl-mesh ubus object state + crash markers
[1] if object missing/dead: /etc/init.d/gl-mesh restart; poll until ubus object + 'prplmesh onboard to'
    appears; re-assert gate flags (onboard=1, new_join_confirmed=1)
[2] arm registrar: enable_wps pbc@all (retry until wps field active/prepare) + trigger_onbd_scan
[3] fire DIRECT adopt: ubus gl-mesh add_nodes maclist=[MAC_24] -> read result
    + 'cntr_add_node'/'adding agent' log lines
[4] if 195's search burst has lapsed: fresh-reset 195 for a new burst (its SEARCH re-lands)
[5] 4-min crash-guarded watch: i1905d 0x0007/0x0008/0x0009, gl-mesh adopt lines, bad-arg delta
    -> auto re-block 195 on crash
[6] hold: 'add nodes success' + 195 OOB root_info (should list Beryl serial a2831544f5fdb6ed)
Reversible: nft re-block is staged; gl-mesh restart is service-only (no reflash)."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
M195 = "MAC_24"
BERYL_SRN = "a2831544f5fdb6ed"

def bsh1(cmd, t=60):
    for k in range(4):
        try:
            b = BerylSSH()
            rc, o, e = b.run(cmd, timeout=t)
            b.close()
            return (o or "").strip()
        except Exception:
            time.sleep(3)
    return "(ssh x4)"

def gl_mesh_object():
    return "gl-mesh" in bsh1("ubus list 2>/dev/null | head -400")

def badarg():
    return int(bsh1("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or 0)

print("== [0] state ==")
print("gl-mesh ubus object:", gl_mesh_object(), "| crashes so far in log:", badarg())

print("\n== [1] ensure gl-mesh up + stable ==")
if not gl_mesh_object():
    print("object missing -> /etc/init.d/gl-mesh restart")
    print(bsh1("/etc/init.d/gl-mesh restart 2>&1 | head -3", t=150))
for i in range(12):
    time.sleep(10)
    if gl_mesh_object():
        print("ubus object back after %ds" % (10 * (i + 1)))
        break
time.sleep(5)
# re-assert gate flags (RAM-safe)
print("flags:", bsh1("grep -aE \"onboard|new_join_confirmed\" /etc/config/gl-mesh"))
ba0 = badarg()
print("crash baseline now:", ba0)
# stability: 30s no new crashes
time.sleep(30)
ba1 = badarg()
print("30s later:", ba1, "->", "STABLE" if ba1 == ba0 else "CRASH-LOOPING (abort)")
if ba1 > ba0:
    print("!! still crash-looping -> re-block 195 and stop")
    bsh1("nft add table inet gl_195block 2>/dev/null; "
         "nft add chain inet gl_195block filter_input '{ type filter hook input priority 0 '}' 2>/dev/null; "
         "nft add rule inet gl_195block filter_input ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; "
         "nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority 0 '}' 2>/dev/null; "
         "nft add rule inet gl_195block filter_fwd ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; echo re-blocked")
    sys.exit(0)

print("\n== [2] arm registrar ==")
armed = False
for i in range(4):
    r = bsh1("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -3", t=25)
    time.sleep(3)
    wps = bsh1("ubus call gl-mesh status 2>/dev/null | grep -aA10 '\"wps\"' | head -12")
    if '"active"' in wps or '"prepare"' in wps:
        armed = True
        print("wps field active/prepare (attempt %d)" % (i + 1))
        break
    print("attempt %d: %s | wps: %s" % (i + 1, r[:80], wps[:120].replace("\n", " ")))
print("trigger_onbd_scan:", bsh1("ubus call gl-mesh trigger_onbd_scan '{}' 2>&1 | head -3")[:80])
print("registrar armed:", armed)

print("\n== [3] fire DIRECT adopt ==")
mk_g = int(bsh1("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
r = bsh1("ubus call gl-mesh add_nodes '{\"maclist\":[\"%s\"]}' 2>&1 | head -6" % M195, t=30)
print("add_nodes ->", r or "(empty result = accepted)")
time.sleep(8)
print("-- gl-mesh adopt lines --")
print(bsh1("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'cntr_add|adding agent|add nodes|PRECONFIG' | tail -8" % mk_g) or "(none yet)")

print("\n== [4] ensure a fresh 195 burst ==")
mk_i = int(bsh1("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
time.sleep(20)
s7 = bsh1("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -ac 'RX src: %s.*0x0007' % 2>/dev/null" % (mk_i, M195))
s7 = bsh1("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -ac '0x0007'" % mk_i)
print("0x0007 SEARCH frames since mark:", s7 or 0)
if not s7 or s7 == "0":
    print("no fresh SEARCH -> re-resetting 195 for a new burst")
    w = Beacon2("192.168.18.1", "admin", PW)
    try:
        if w.login():
            rr = w.s.post(w.base + "/restore_web_app.cgi?restore_glb", data="csrf_token=%s" % w.token,
                           timeout=12, allow_redirects=False)
            print("195 reset ->", rr.status_code, rr.text.strip()[:60])
    except Exception as e:
        print("18.1 reset ERR", str(e)[:60])

print("\n== [5] watch 4 min (crash-guarded) ==")
mk_i = int(bsh1("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
mk_g = int(bsh1("wc -l < /var/log/gl-mesh 2>/dev/null") or 0)
add_ok = False
for i in range(24):
    time.sleep(10)
    d = {"wsc": bsh1("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -aE '0x0009|0x000c' | tail -3" % mk_i, t=15),
         "rx":  bsh1("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -a 'RX src: %s' | grep -aoE 'type: 0x[0-9a-f]{4} [A-Z_]+' | tail -4" % (mk_i, M195), t=15),
         "gl":  bsh1("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'adding agent|add nodes|PRECONFIG-CANDIDATE|SUCCESS' | tail -4" % mk_g, t=15),
         "ba":  bsh1("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=15)}
    ba = int(d["ba"] or 0)
    line = "[%2ds]" % (10 * (i + 1))
    if d["rx"]:  line += " RX: " + d["rx"].replace("\n", " | ")[:200]
    if d["wsc"]: line += " WSC: " + d["wsc"].replace("\n", " ")[:160]
    if d["gl"]:  line += " GL: " + d["gl"].replace("\n", " | ")[:180]
    if ba > ba0:
        print(line + "  !! CRASH +%d -> RE-BLOCKING" % (ba - ba0))
        print(bsh1("nft add table inet gl_195block 2>/dev/null; "
                    "nft add chain inet gl_195block filter_input '{ type filter hook input priority 0 '}' 2>/dev/null; "
                    "nft add rule inet gl_195block filter_input ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; "
                    "nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority 0 '}' 2>/dev/null; "
                    "nft add rule inet gl_195block filter_fwd ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; echo re-blocked"))
        break
    if line != "[%2ds]" % (10 * (i + 1)):
        print(line)
    if "add nodes success" in d["gl"]:
        add_ok = True
        break
    mk_i = int(bsh1("wc -l < /var/log/i1905d.log 2>/dev/null") or mk_i)
    mk_g = int(bsh1("wc -l < /var/log/gl-mesh 2>/dev/null") or mk_g)

print("\n== [6] hold + self-view ==")
st = bsh1("ubus call gl-mesh status 2>/dev/null | head -c 400")
print("gl-mesh status:", st.replace("\n", " ")[:260] or "(object gone?)")
try:
    s = Beacon2("192.168.18.1", "admin", PW)
    if s.login():
        ms = s.get("mesh_status_web_app.cgi")
        print("195 root_info:", json.dumps(ms.get("root_info"))[:240])
        print("195 root_info lists Beryl:", BERYL_SRN in json.dumps(ms.get("root_info")))
        print("195 workMode:", s.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
except Exception as e:
    print("195 web:", str(e)[:70])
print("add_nodes_success:", add_ok)
print("\nDONE")



"""GL-SIDE COMPLETION: add_nodes + onbd trigger on the now-STABLE keypair-holding gl-mesh,
watch for Beryl TX 0x0009 WSC M1 -> 195 association -> topology. Crash-guarded.
[1] state: gl-mesh up, cntr key evidence, node_add_status, 195 web re-probe @8.227 (post-boot)
[2] ubus gl-mesh add_nodes [MAC_24]  (fresh stable instance this time)
[3] 4-min watch: Beryl TX 0x0009/0x000c to 195, 195 fronthail assoc (iw station),
    gl-mesh 'adding agent'/'add nodes', get_topology; crash-guard re-block on move
[4] verdict + 195 root_info (via 8.227 if reachable)"""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
import paramiko
from nokia_beacon2 import Beacon2

HOST, USER, GLPW = "192.168.8.1", "root", os.environ.get("GLPW", "__GLPW__")
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
M195 = "MAC_24"

def connect():
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    return c
def run(c, cmd, t=90):
    ch=c.get_transport().open_session(); ch.settimeout(t); ch.exec_command(cmd)
    out=b""
    while True:
        d=ch.recv(1<<20)
        if d: out+=d
        elif ch.exit_status_ready(): break
    return out.decode(errors="replace")

print("== [1] state ==")
c=connect()
out = run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
            "NADD=$(ubus call gl-mesh status 2>/dev/null | grep -ao '\"node_add_status\": \"[a-z_]*\"') "
            "CODE=$(ubus call gl-mesh status 2>/dev/null | grep -ao '\"code\": \"[0-9]*\"') "
            "RX=$(grep -ac 'RX src: e0:1f:2b' /var/log/i1905d.log) TX=$(grep -ac 'TX.*dst: e0:1f:2b' /var/log/i1905d.log)", 40)
print(out.strip())
ba0 = int(out.split("CRASH=")[1].split()[0])
IL = int(run(c, "wc -l < /var/log/i1905d.log 2>/dev/null", 40).strip() or "0")
GL = int(run(c, "wc -l < /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")
if "UP=0" in out:
    print("gl-mesh DOWN -> start it"); run(c, "/etc/init.d/gl-mesh start 2>&1|head -2", 90); time.sleep(15)
    c.close(); c=connect()
    IL = int(run(c, "wc -l < /var/log/i1905d.log 2>/dev/null", 40).strip() or "0")
    GL = int(run(c, "wc -l < /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")

# re-probe 195 web @8.227 (challenge may work now post-boot)
wip=None
for ip in ["192.168.8.227", "192.168.8.195", "192.168.8.199"]:
    try:
        w = Beacon2(ip, "admin", PW)
        d = w.login()
        if isinstance(d, dict) and "sid" in d:
            chk = w.get("login_app.cgi?chk")
            if chk.get("gwsnum") == "ALCLB2A55934":
                print("195 web @%s: workMode=%s root_info=%s" % (ip,
                    w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"),
                    json.dumps(w.get("mesh_status_web_app.cgi").get("root_info"))[:200]))
                wip=(ip,w); break
    except Exception as e:
        print("195 @%s: %s" % (ip, str(e)[:70]))

print("\n== [2] FIRE add_nodes (stable gl-mesh) ==")
run(c, "ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1|head -2", 30)
r = run(c, "ubus call gl-mesh add_nodes '{\"maclist\":[\"%s\"]}' 2>&1 | head -6" % M195, 30)
print("add_nodes ->", r.strip() or "(accepted, empty result)")
run(c, "ubus call gl-mesh trigger_onbd_scan '{}' 2>&1 | head -2", 30)
time.sleep(5)
print("i1905d new lines:", run(c, "awk 'NR>+%d' /var/log/i1905d.log | grep -a 'e0:1f:2b' | tail -4" % IL, 40).strip()[:300])
IL = int(run(c, "wc -l < /var/log/i1905d.log 2>/dev/null", 40).strip() or IL)
GL = int(run(c, "wc -l < /var/log/gl-mesh 2>/dev/null", 40).strip() or GL)
print("gl-mesh adopt lines:", run(c, "awk 'NR>+%d' /var/log/gl-mesh | grep -aiE 'adding agent|add nodes|PRECONFIG|SUCCESS|cntr_add' | tail -5" % GL, 40).strip() or "(none)")
GL = int(run(c, "wc -l < /var/log/gl-mesh 2>/dev/null", 40).strip() or GL)
c.close()

print("\n== [3] 4-min watch for WSC M1 + association ==")
adopted=False; wsc_seen=False
for i in range(24):
    time.sleep(10)
    try: c=connect()
    except Exception: print("  +%2ds: ssh blip" % (10*(i+1))); continue
    tx = run(c, "awk 'NR>+%d' /var/log/i1905d.log | grep -a 'dst: e0:1f:2b' | grep -aoE 'type: 0x[0-9a-f]+ [A-Z_]+' | sort | uniq -c" % IL, 40)
    rx = run(c, "awk 'NR>+%d' /var/log/i1905d.log | grep -a 'RX src: e0:1f:2b' | grep -aoE 'type: 0x[0-9a-f]+ [A-Z_]+' | sort | uniq -c" % IL, 40)
    iw = run(c, "iw station 2>/dev/null | grep -B3 'e0:1f:2b' | head -8", 40).strip()
    gl = run(c, "awk 'NR>+%d' /var/log/gl-mesh | grep -aiE 'adding agent|add nodes|PRECONFIG|SUCCESS|cntr_add|on_pairing' | tail -3" % GL, 40).strip()
    topo = "e0:1f:2b" in run(c, "ubus call gl-mesh get_topology 2>/dev/null", 40)
    ba = int(run(c, "grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")
    up = "UP=1" in run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh)", 40)
    print("  +%2ds: crash=%d up=%s topo195=%s" % (10*(i+1), ba, up, topo))
    if tx.strip(): print("     Beryl->195: " + tx.strip().replace("\n"," | ")[:200])
    if rx.strip(): print("     195->Beryl: " + rx.strip().replace("\n"," | ")[:200])
    if iw:  print("     assoc: " + iw.replace("\n"," | ")[:200])
    if gl:  print("     gl-mesh: " + gl.replace("\n"," | ")[:200])
    if "0x0009" in tx or "0x000c" in tx: wsc_seen=True
    if ba > ba0 or not up:
        print("  !! crash move -> RE-BLOCK")
        run(c, ("nft add table inet gl_195block 2>/dev/null; "
                "nft add chain inet gl_195block filter_input '{ type filter hook input  priority filter; }' 2>/dev/null; "
                "nft add rule  inet gl_195block filter_input  'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; "
                "nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; "
                "nft add rule  inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; "
                "/etc/init.d/gl195block start 2>/dev/null; echo re-blocked"), 40)
        c.close(); print("guard failed; re-blocked."); sys.exit(0)
    IL = int(run(c, "wc -l < /var/log/i1905d.log 2>/dev/null", 40).strip() or IL)
    GL = int(run(c, "wc -l < /var/log/gl-mesh 2>/dev/null", 40).strip() or GL)
    if topo:
        adopted=True
        print("  >>> 195 IN GL TOPOLOGY")
        print(run(c, "ubus call gl-mesh get_topology 2>/dev/null | head -c 500", 40).strip()[:400])
        break
    c.close()

print("\n== [4] verdict ==")
print("wsc_m1_seen=%s adopted=%s crash=%d" % (wsc_seen, adopted, ba0))
if wip:
    try:
        ip, w = wip
        print("195 root_info now:", json.dumps(w.get("mesh_status_web_app.cgi").get("root_info"))[:260])
        print("195 workMode:", w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
    except Exception as e:
        print("195 re-probe: %s" % str(e)[:70])
if not adopted:
    print("IF NO WSC M1 FROM ADD_NODES: Beryl's registrar may need the Nokia-app code path (onbd_code) or 195 PBC.")
    print("IF add_nodes returned 'cntr has no pubkey': gl-mesh CNTR keypair absent -> flash workstream / re-start gl-mesh and retry.")
print("DONE")




"""POST-RECOVERY: re-read Beryl (retry connect), full 195 i1905 frame census, identify 195's new web IP
(probably 8.227; 8.212 is the PC itself), drive its zerotouch writer if reachable, final crash-guarded watch."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
import paramiko
from nokia_beacon2 import Beacon2

HOST, USER, GLPW = "192.168.8.1", "root", os.environ.get("GLPW", "__GLPW__")
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")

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

# [A] recover
ok=False
for k in range(8):
    try:
        c=connect(); ok=True; break
    except Exception as e:
        print("ssh retry %d: %s" % (k+1, str(e)[:70])); time.sleep(5)
if not ok:
    print("Beryl still unreachable - waiting longer; re-run later"); sys.exit(0)
out = run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
            "GUARDL=$(wc -l < /tmp/ffi_guard.log 2>/dev/null) TOP=$(ubus call gl-mesh get_topology 2>/dev/null | head -c 300)", 40)
print("[A] Beryl:", out.strip().replace("\n"," ")[:300])

# [B] full 195 i1905 census (whole log, types + WSC/SEARCH presence)
print("\n[B] 195 i1905 frame census (whole i1905d log):")
cen = run(c, "grep -a 'e0:1f:2b' /var/log/i1905d.log | grep -aoE '(RX|TX) src: [0-9a-f:]{17} .*type: 0x[0-9a-f]+ [A-Z_]+' | grep -aoE '(RX|TX) src: [0-9a-f:]{17}.*type: 0x[0-9a-f]+ [A-Z_]+' | sed 's/ mid.*//; s/ flag.*//' | awk '{print $1, $2, $3, $10, $11}' | sort | uniq -c | sort -rn | head -25", 60)
print(cen.strip() or "(no 195 frames at all)")
wsc = run(c, "grep -ac '0x0009\\|0x000c' /var/log/i1905d.log; grep -a '0x0009\\|0x000c' /var/log/i1905d.log | head -3", 40)
print("WSC frames (0x0009/0x000c):", wsc.strip()[:300])
glx = run(c, "grep -aiE 'adding agent|add nodes|PRECONFIG|on_pairing|SUCCESS' /var/log/gl-mesh | tail -5", 40)
print("gl-mesh adopt lines:", glx.strip() or "(none)")

# [C] 195 new web IP: 8.227 likely (8.212 = our PC). Login + serial confirm.
print("\n[C] 195 web identification:")
wip=None
for ip in ["192.168.8.227", "192.168.8.199", "192.168.8.195"]:
    try:
        w = Beacon2(ip, "admin", PW)
        d = w.login()
        if isinstance(d, dict) and "sid" in d:
            chk = w.get("login_app.cgi?chk")
            sn = chk.get("gwsnum")
            print("  %s: login OK serial=%s onboard=%s gwready=%s" % (ip, sn, chk.get("onboard"), chk.get("gwready")))
            if sn == "ALCLB2A55934":
                wip = ip; w195 = w; break
            else:
                print("   (serial mismatch %s - not 195)" % sn)
    except Exception as e:
        print("  %s: %s" % (ip, str(e)[:60]))
if wip:
    ip, w = wip, w195
    wm = w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
    ri = w.get("mesh_status_web_app.cgi").get("root_info")
    print("  195 @%s: workMode=%s root_info=%s" % (ip, wm, json.dumps(ri)[:200]))
    stz = w.get("whw_zerotouchonb_status_app.cgi")
    print("  zerotouch status:", json.dumps(stz)[:260])
    print("  >> firing zerotouch writer (OOB window):")
    accepted=False
    for body in ["act=start&gmode=start", "gmode=start", "act=start"]:
        r = w.s.post(w.base + "/whw_zerotouchonb_app.cgi", data=("csrf_token=%s&%s" % (w.token, body)), timeout=15)
        t = r.text.strip()
        print("   zerotouch %-24s -> %d %s" % (body, r.status_code, t[:150]))
        if r.status_code == 200 and "403" not in t and '"result":-1' not in t:
            accepted=True; break
    if accepted:
        time.sleep(8)
        print("  root_info after trigger:", json.dumps(w.get("mesh_status_web_app.cgi").get("root_info"))[:240])

# [D] final 120s crash-guarded watch
print("\n[D] 120s final watch:")
ba0 = int(run(c, "grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")
IL = int(run(c, "wc -l < /var/log/i1905d.log 2>/dev/null", 40).strip() or "0")
GL = int(run(c, "wc -l < /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")
for i in range(12):
    time.sleep(10)
    try:
        c=connect()
    except Exception:
        print("  +%2ds: ssh blip" % (10*(i+1))); continue
    rx = run(c, "awk 'NR>+%d' /var/log/i1905d.log | grep -a 'e0:1f:2b' | grep -aoE 'type: 0x[0-9a-f]+ [A-Z_]+' | sort | uniq -c" % IL, 40)
    topo = "e0:1f:2b" in run(c, "ubus call gl-mesh get_topology 2>/dev/null", 40)
    ba = int(run(c, "grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")
    up = "UP=1" in run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh)", 40)
    line = "  +%2ds: crash=%d up=%s topo195=%s" % (10*(i+1), ba, up, topo)
    if rx.strip(): line += " i1905: " + rx.strip().replace("\n"," | ")[:200]
    print(line)
    IL = int(run(c, "wc -l < /var/log/i1905d.log 2>/dev/null", 40).strip() or IL)
    if ba > ba0 or not up:
        print("  !! crash move -> RE-BLOCK")
        print(run(c, ("nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input  priority filter; }' 2>/dev/null; "
                      "nft add rule  inet gl_195block filter_input  'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; "
                      "nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; "
                      "nft add rule  inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; /etc/init.d/gl195block start 2>/dev/null; echo re-blocked"), 40).strip())
        c.close(); break
    if topo:
        print("  >>> 195 IN GL TOPOLOGY!")
        print(run(c, "ubus call gl-mesh get_topology 2>/dev/null | head -c 500", 40).strip())
        break
    c.close()
print("DONE")




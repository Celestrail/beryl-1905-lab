"""FIRE NOW - 18.1 OOB zero-touch window is LIVE. Arm 195 joiner side + Beryl adopt, tight.
[1] 18.1 login (OOB-ROOT): chk, zerotouch status, fire zerotouch start (OOB => accepted)
[2] Beryl: re-arm registrar (enable_wps + trigger_onbd_scan + add_nodes best-effort short)
[3] 60s crash-guarded watch: 195 i1905 RX types (0x0007 SEARCH!), WSC 0x0009/0x000c,
    onbd_scan_status nodes, get_topology, gl-mesh authorize lines; re-block on crash move
Reversible."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
M195 = "MAC_24"
def q(c, t=40):
    b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()

print("== [1] 18.1 OOB zero-touch arm ==")
w = Beacon2("192.168.18.1", "admin", PW)
d = w.login()
if not (isinstance(d, dict) and "sid" in d):
    print("18.1 login FAILED:", str(d)[:120], "-> OOB window may have lapsed; re-reset & retry"); sys.exit(0)
chk = w.get("login_app.cgi?chk")
print("18.1 chk: serial=%s onboard=%s gwstatus=%s gwready=%s" % (chk.get("gwsnum"), chk.get("onboard"), chk.get("gwstatus"), chk.get("gwready")))
try:
    zt = w.get("whw_zerotouchonb_status_app.cgi"); print("zerotouch status:", json.dumps(zt)[:300])
except Exception as e:
    print("zt status err:", str(e)[:60])
fired = False
for body in ["act=start&gmode=start", "gmode=start", "act=start", "start=1"]:
    try:
        r = w.s.post(w.base + "/whw_zerotouchonb_app.cgi", data=("csrf_token=%s&%s" % (w.token, body)), timeout=12)
        t = r.text.strip()
        print("zt start %-20s -> %d %s" % (body, r.status_code, t[:130]))
        if r.status_code == 200 and "403" not in t and '"result":-1' not in t:
            fired = True; break
    except Exception as e:
        print("zt start %-20s -> %s" % (body, str(e)[:50]))
print("ZERO-TOUCH FIRED:", fired)
# re-read to confirm it transitioned toward onboarding / root_info lists Beryl
try:
    ms = w.get("mesh_status_web_app.cgi"); print("root_info:", json.dumps(ms.get("root_info"))[:240])
except Exception as e: print("root_info re-read:", str(e)[:50])

print("\n== [2] Beryl re-arm registrar ==")
print(q("echo UP=$(ubus list 2>/dev/null|grep -ac gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null)"))
ba0 = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
q("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1|head -1; ubus call gl-mesh trigger_onbd_scan '{}' 2>&1|head -1")
# best-effort add_nodes (short; may time out - fine, scan is what matters)
q("timeout 12 ubus call gl-mesh add_nodes '{\"maclist\":[\"%s\"]}' 2>&1 | head -2" % M195, t=20)
print("registrar hot; onbd_code:", q("ubus call gl-mesh status 2>/dev/null | grep -aA2 onbd_code | head -3").replace("\n"," ")[:90])

print("\n== [3] 60s crash-guarded watch ==")
IL = int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or "0")
GL = int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or "0")
adopted = False
for i in range(6):
    time.sleep(10)
    rx = q("awk 'NR>+%d' /var/log/i1905d.log | grep -a 'RX src: e0:1f:2b' | grep -aoE 'type: 0x[0-9a-f]+ [A-Z_]+ .*ifname: [a-z0-9]+' | sed 's/mid.*//' | sort | uniq -c" % IL)
    wsc = q("awk 'NR>+%d' /var/log/i1905d.log | grep -ac '0x0009\\|0x000c'" % IL)
    gl = q("awk 'NR>+%d' /var/log/gl-mesh | grep -aiE 'PRECONFIG|adding agent|got valid|invalid format|authorized|SUCCESS|on_pairing' | tail -4" % GL)
    st = q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 200").replace("\n"," ")
    topo = "e0:1f:2b" in q("ubus call gl-mesh get_topology 2>/dev/null")
    ba = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
    up = "UP=1" in q("echo UP=$(ubus list 2>/dev/null|grep -ac gl-mesh)")
    print(" +%2ds: up=%s crash=%d wsc_new=%s scan=[%s] topo=%s" % (10*(i+1), up, ba, wsc, st[:55], topo))
    if rx: print("   195->Beryl i1905: " + rx.replace("\n"," | ")[:220])
    if gl: print("   gl-mesh: " + gl.replace("\n"," | ")[:200])
    IL = int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or IL); GL = int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or GL)
    if ba > ba0 or not up:
        print(" !! crash/down -> RE-BLOCK 195")
        q("nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_input 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; /etc/init.d/gl195block start; echo blocked")
        print(q("tail -5 /var/log/gl-mesh")); sys.exit("guard failed; re-blocked")
    if topo: adopted=True; print(" >>> 195 IN GL TOPOLOGY!"); break

print("\n== [4] 195 self-view ==")
try:
    ms = w.get("mesh_status_web_app.cgi")
    print("root_info:", json.dumps(ms.get("root_info"))[:300])
    print("zerotouch:", json.dumps(w.get("whw_zerotouchonb_status_app.cgi"))[:240])
except Exception as e: print("195 re-read:", str(e)[:60])
print("\n== verdict ==")
print("adopted=%s | zerotouch_fired=%s | Beryl crash %s" % (adopted, fired, ba0))
print("if 195 RX still 0 after zerotouch: 195's OOB backhaul cable must reach Beryl eth1 (i1905d monitored); OOB mgmt (18.x on PC) alone can't carry i1905.")
print("DONE")



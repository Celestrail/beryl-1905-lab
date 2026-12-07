"""195 remote-reset from 8.195 (AP_Bridge -> OOB-ROOT, joiner armed) + Beryl adopt.
[1] 195 @8.195: login, chk, fire restore_glb (200 done reboot)
[2] wait ~45s; 195 OOB web should reappear at 18.1 -> login -> read workMode/root_info/zerotouch;
    try zerotouch start (OOB window)
[3] Beryl: re-arm registrar + trigger_onbd_scan + add_nodes; 4-min crash-guarded watch:
    i1905d 0x0007 SEARCH from 195, 0x0008 reply, WSC 0x0009/0x000c, gl-mesh authorize/adding-agent,
    onbd_scan_status nodes, get_topology
[4] verdict incl. cabling answer (if 0 i1905 frames -> 195 backhaul cable must be on Beryl eth1)
Reversible: overlays persist; re-block 195 on crash move; 195 reset is its own factory default."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
M195 = "MAC_24"
def q(c, t=60):
    b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()

print("== [1] 195 @8.195 remote reset ==")
w = Beacon2("192.168.8.195", "admin", PW)
d = w.login()
if not (isinstance(d, dict) and "sid" in d):
    print("8.195 login FAILED:", str(d)[:140]); sys.exit(0)
chk = w.get("login_app.cgi?chk")
print("pre-reset: serial=%s onboard=%s workMode=%s" % (chk.get("gwsnum"), chk.get("onboard"),
      w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")))
rr = w.s.post(w.base + "/restore_web_app.cgi?restore_glb", data="csrf_token=%s" % w.token,
              timeout=15, allow_redirects=False)
print("restore_glb -> %d %s" % (rr.status_code, rr.text.strip()[:80]))
if rr.status_code != 200:
    print("reset FAILED - abort (195 still AP_Bridge @8.195, Beryl side intact)"); sys.exit(0)

print("\n== [2] OOB window: wait for 18.1 (up to 120s) ==")
oob = None
for i in range(24):
    time.sleep(5)
    try:
        cand = Beacon2("192.168.18.1", "admin", PW)
        dd = cand.login()
        if isinstance(dd, dict) and "sid" in dd:
            sn = cand.get("login_app.cgi?chk").get("gwsnum")
            if sn == "ALCLB2A55934":
                oob = cand
                print("18.1 OOB back at +%ds (serial %s)" % (5*(i+1), sn)); break
    except Exception:
        pass
if oob:
    c2 = oob.get("login_app.cgi?chk")
    print("OOB chk: onboard=%s gwstatus=%s gwready=%s" % (c2.get("onboard"), c2.get("gwstatus"), c2.get("gwready")))
    print("OOB workMode:", oob.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
    print("OOB root_info:", json.dumps(oob.get("mesh_status_web_app.cgi").get("root_info"))[:220])
    try:
        st = oob.get("whw_zerotouchonb_status_app.cgi"); print("zerotouch status:", json.dumps(st)[:240])
    except Exception as e:
        print("zt status:", str(e)[:60])
    for body in ["act=start&gmode=start", "gmode=start", "act=start"]:
        try:
            r = oob.s.post(oob.base + "/whw_zerotouchonb_app.cgi", data=("csrf_token=%s&%s" % (oob.token, body)), timeout=12)
            t = r.text.strip()
            print("zt start %-20s -> %d %s" % (body, r.status_code, t[:120]))
            if r.status_code == 200 and "403" not in t and '"result":-1' not in t:
                print(">>> zerotouch accepted in OOB window"); break
        except Exception as e:
            print("zt start %-20s -> %s" % (body, str(e)[:50]))
else:
    print("18.1 did not reappear within 120s (OOB cable not on PC?) - continuing Beryl-side watch; 195 i1905 still counts")

print("\n== [3] Beryl re-arm + adopt watch 4min (crash-guarded) ==")
ba0 = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
print(q("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1|head -1; "
        "ubus call gl-mesh trigger_onbd_scan '{}' 2>&1|head -1; "
        "ubus call gl-mesh add_nodes '{\"maclist\":[\"%s\"]}' 2>&1 | head -3" % M195)[:300])
IL = int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or "0")
GL = int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or "0")
q("touch /tmp/_195mark_%s" % int(time.time()))
adopted = False
for i in range(24):
    time.sleep(10)
    rx = q("awk 'NR>+%d' /var/log/i1905d.log | grep -a 'RX src: e0:1f:2b' | grep -aoE 'type: 0x[0-9a-f]+ [A-Z_]+ .*ifname: [a-z0-9]+' | sed 's/mid.*//' | sort | uniq -c | tail -8" % IL)
    tx = q("awk 'NR>+%d' /var/log/i1905d.log | grep -a 'dst: e0:1f:2b' | grep -aoE 'type: 0x[0-9a-f]+ [A-Z_]+' | sort | uniq -c | tail -6" % IL)
    gl = q("awk 'NR>+%d' /var/log/gl-mesh | grep -aiE 'adding agent|PRECONFIG|got valid|invalid format|authorized|SUCCESS' | tail -4" % GL)
    st = q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 220").replace("\n", " ")
    topo = "e0:1f:2b" in q("ubus call gl-mesh get_topology 2>/dev/null")
    ba = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
    up = "UP=1" in q("echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh)")
    line = "  +%2ds: up=%s crash=%d scan=[%s] topo=%s" % (10*(i+1), up, ba, st[:55], topo)
    print(line)
    if rx: print("      195->Beryl: " + rx.replace("\n", " | ")[:220])
    if tx: print("      Beryl->195: " + tx.replace("\n", " | ")[:160])
    if gl: print("      gl-mesh: " + gl.replace("\n", " | ")[:200])
    IL = int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or IL); GL = int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or GL)
    if ba > ba0 or not up:
        print("  !! crash/down -> RE-BLOCK 195")
        q("nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_input 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; /etc/init.d/gl195block start; echo blocked")
        print(q("tail -5 /var/log/gl-mesh")); sys.exit("guard failed; re-blocked")
    if topo:
        adopted = True
        print("  >>> 195 IN GL TOPOLOGY!"); break

print("\n== [4] verdict ==")
tot195 = q("grep -ac 'e0:1f:2b' /var/log/i1905d.log 2>/dev/null")
print("adopted=%s | 195 i1905 lines now: %s | Beryl crash %s" % (adopted, tot195, q("grep -ac 'bad argument #2' /var/log/gl-mesh")))
if not adopted and tot195 in ("0", ""):
    print(">>> 195 is emitting NO i1905 to Beryl. CABLE answer: 195's backhaul/fronthaul cable must plug into Beryl's eth1")
    print("    (the wired-backhaul port i1905d monitors; br-lan LAN ports are not monitored by i1905d).")
    print("    With OOB-ROOT 195 + that cable + Beryl's open gate, the next PBC/zero-touch will complete.")
print("DONE")



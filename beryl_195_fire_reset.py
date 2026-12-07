"""FIRE: remote factory-reset 195 (18.1, QR-set creds) -> OOB i1905 boot burst -> Beryl open-gate adopt.
[1] pre-state + baseline crash; find 195 admin (18.1 first, then 8.x), verify serial, fire restore_glb
[2] Beryl: enable_wps + trigger_onbd_scan (registrar hot)
[3] 20-min crash-guarded watch @30s: 195 i1905d RX census (esp 0x0007/0x0008), WSC 0x0009/0x000c,
    gl-mesh adopt lines (adding agent / got valid / invalid format / PRECONFIG / on_pairing / SUCCESS),
    onbd_scan_status, get_topology; RE-BLOCK + stop on any crash move
[4] verdict + 195 self-view (root_info/is_rgw/workMode) when admin re-reachable
Reversible: 195 = its own factory default; Beryl overlays untouched."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
SRN = "ALCLB2A55934"; M195 = "MAC_24"

def q(c, t=40):
    b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()

print("== [1] fire reset ==")
W = None
for ip in ["192.168.18.1", "192.168.8.195", "192.168.8.199", "192.168.8.227"]:
    try:
        w = Beacon2(ip, "admin", PW); d = w.login()
        if isinstance(d, dict) and "sid" in d and w.get("login_app.cgi?chk").get("gwsnum") == SRN:
            W = (ip, w); print("195 admin @ %s (serial %s)" % (ip, SRN)); break
        print("%s: no 195" % ip)
    except Exception as e: print("%s: %s" % (ip, str(e)[:40]))
if not W:
    print("195 admin unreachable - abort; is OOB cable on PC?"); sys.exit(1)
ip, w = W
rr = w.s.post("https://%s/restore_web_app.cgi?restore_glb" % ip, data="csrf_token=%s" % w.token, timeout=20, allow_redirects=False)
print("restore_glb -> %d %s" % (rr.status_code, rr.text.strip()[:50]))
if rr.status_code != 200:
    print("reset rejected - aborting"); sys.exit(1)
print("baseline: CRASH=%s GUARD=%s PRECFG=%s" % (
    q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null"),
    q("grep -ac INSTALLED /tmp/ffi_guard.log 2>/dev/null"),
    q("grep -ac LOADED /tmp/preconfig.log 2>/dev/null")))
ba0 = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")

print("\n== [2] registrar hot ==")
q("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1|head -1; ubus call gl-mesh trigger_onbd_scan '{}' 2>&1|head -1")
print("onbd_code:", q("ubus call gl-mesh status 2>/dev/null | grep -aA2 onbd_code | head -3").replace("\n"," ")[:80])
IL0 = int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or "0")
GL0 = int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or "0")

print("\n== [3] 20-min crash-guarded adopt watch ==")
adopted = False; saw7 = False; last_gl = ""
for i in range(40):
    time.sleep(30)
    rx = q("awk 'NR>+%d' /var/log/i1905d.log | grep -a 'RX src: e0:1f:2b' | grep -aoE 'type: 0x[0-9a-f]+ [A-Z_]+ .*ifname: [a-z0-9]+' | sed 's/mid.*//' | sort | uniq -c | tail -8" % IL0)
    wsc_new = q("awk 'NR>+%d' /var/log/i1905d.log | grep -ac '0x0009\\|0x000c'" % IL0)
    gl_new = q("awk 'NR>+%d' /var/log/gl-mesh | grep -aiE 'adding agent|got valid|invalid format|PRECONFIG|agent auth|on_pairing|SUCCESS|adopt' | tail -4" % GL0)
    st = q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 140").replace("\n"," ")
    topo = "e0:1f:2b" in q("ubus call gl-mesh get_topology 2>/dev/null")
    ba = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
    up = q("ubus list 2>/dev/null|grep -ac gl-mesh") == "1"
    skip = q("grep -ac SKIP /tmp/ffi_guard.log 2>/dev/null")
    if "0x0007" in rx: saw7 = True
    if rx or gl_new or topo or int(wsc_new or 0) > 0:
        print(" m+%3d up=%s crash=%d guardskips=%s scan=[%s] topo=%s" % (30*(i+1)//60*60/30, up, ba, skip, st[:50], topo))
        if rx: print("   195 RX: " + rx.replace("\n"," | ")[:260])
        if wsc_new != "0": print("   WSC frames new: " + wsc_new)
        if gl_new and gl_new != last_gl: print("   gl-mesh: " + gl_new.replace("\n"," | ")[:260]); last_gl = gl_new
    if ba > ba0 or not up:
        print(" !! crash=%d (baseline %d) up=%s -> RE-BLOCK 195" % (ba, ba0, up))
        q("nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_input 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; /etc/init.d/gl195block start; echo blocked")
        print(q("tail -6 /var/log/gl-mesh")); sys.exit("guard tripped; 195 re-blocked; gl-mesh stable")
    IL0 = int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or IL0)
    GL0 = int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or GL0)
    if topo: adopted = True; print(" m+%d >>> 195 IN GL TOPOLOGY!" % (30*(i+1))); break

print("\n== [4] verdict ==")
print("adopted=%s | saw_0x0007=%s | 195 RX total(whole log)=%s | wsc_total=%s | Beryl crash baseline %d now %s" % (
    adopted, saw7, q("grep -ac 'RX src: e0:1f:2b' /var/log/i1905d.log"),
    q("grep -ac '0x0009\\|0x000c' /var/log/i1905d.log"), ba0, q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null")))
print("final scan:", q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 160").replace("\n"," "))
print("final topo:", q("ubus call gl-mesh get_topology 2>/dev/null | head -c 200").replace("\n"," "))
print("gl-mesh latest adopt-related:", q("tail -800 /var/log/gl-mesh | grep -aiE 'adding agent|got valid|invalid format|PRECONFIG|agent auth|on_pairing|SUCCESS' | tail -5") or "(none)")
# 195 self-view when admin back
for ip in ["192.168.18.1", "192.168.8.195", "192.168.8.199"]:
    try:
        t2 = time.time()
        wk = Beacon2(ip, "admin", PW); d2 = wk.login()
        if isinstance(d2, dict) and "sid" in d2 and wk.get("login_app.cgi?chk").get("gwsnum") == SRN:
            ms = wk.get("mesh_status_web_app.cgi")
            print("195 @%s: workMode=%s is_rgw=%s root=%s beacons=%s" % (
                ip, ms.get("workMode"), json.dumps(ms.get("is_rgwSerialNo"))[:90],
                json.dumps(ms.get("root_info"))[:140], json.dumps(ms.get("beacon_detail"))[:120]))
            break
    except Exception: pass
if adopted:
    print("\n>>> 195 ADOPTED into Beryl GL mesh. Verify >5 min hold + GL web Node_b3:81 ONLINE, then repeat for 193.")
if saw7 and not adopted:
    print(">>> 195 SEARCH landed but GL did NOT finalize -> check 'invalid format agent scan vie' above; that's the OUI-parse gate (§1b shadow).")
if not saw7 and not adopted:
    print(">>> No 0x0007 in 20 min. Bursts were historically sparse (+3m/+47m). Rerun this script ~30 min later (195 still OOB),")
    print("    OR the remaining wall is 195 OOB-ROOT self-claim (i1905d in 'Router' role never searches) -> next: onbd_controller OUI-shadow patch or 4.11.3 flash.")
print("DONE-FIRE-RESET")



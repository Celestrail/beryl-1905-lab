"""Boot-burst adopt: 195 admin (sweep 18.1/8.x, QR-set creds admin/__PSK_CANDIDATE__) -> restore_glb
-> 195 boots OOB and emits 0x0007 AP_AUTOCONFIGURATION_SEARCH burst (proven post-reset behavior,
21:51/22:38) -> Beryl's OPEN GL gate + cycling onboarding scan catches it -> WSC -> topology.
5-min crash-guarded watch on Beryl; re-block 195 on any crash move; then re-poll 195 beacon table."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
SRN = "ALCLB2A55934"
M195 = "MAC_24"

def q(c, t=40):
    b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()

print("== [0] Beryl pre-state ==")
print(q("echo UP=$(ubus list 2>/dev/null|grep -ac gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
        "PRECFG=$(grep -ac LOADED /tmp/preconfig.log 2>/dev/null) GUARD=$(grep -ac INSTALLED /tmp/ffi_guard.log 2>/dev/null)"))
ba0 = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
q("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1|head -1; ubus call gl-mesh trigger_onbd_scan '{}' 2>&1|head -1")
print("onbd_code:", q("ubus call gl-mesh status 2>/dev/null | grep -aA2 onbd_code | head -3").replace("\n"," ")[:80])
IL0 = int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or "0")
GL0 = int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or "0")

print("\n== [1] find 195 admin + fire restore_glb ==")
W = None
for ip in ["192.168.18.1","192.168.8.195","192.168.8.199","192.168.8.227"]:
    try:
        w = Beacon2(ip, "admin", PW)
        d = w.login()
        if isinstance(d, dict) and "sid" in d:
            sn = w.get("login_app.cgi?chk").get("gwsnum")
            if sn == SRN:
                W = (ip, w)
                print("%s: LIVE 195 (serial %s, onboard=%s)" % (ip, sn, w.get("login_app.cgi?chk").get("onboard")))
                break
            print("%s: open but serial=%s" % (ip, sn))
        else:
            print("%s: no session" % ip)
    except Exception as e:
        print("%s: %s" % (ip, str(e)[:50]))
if not W:
    print("195 admin unreachable on all candidates - aborting (OOB cable to PC? 195 powered?)"); sys.exit(0)
ip, w = W
rr = w.s.post("https://%s/restore_web_app.cgi?restore_glb" % ip, data="csrf_token=%s" % w.token, timeout=20, allow_redirects=False)
print("restore_glb -> %d %s" % (rr.status_code, rr.text.strip()[:60]))
if rr.status_code != 200:
    print("reset not accepted - aborting watch"); sys.exit(0)

print("\n== [2] 5-min crash-guarded boot-burst watch ==")
adopted = False; saw7 = False
for i in range(15):
    time.sleep(20)
    rx = q("awk 'NR>+%d' /var/log/i1905d.log | grep -a 'RX src: e0:1f:2b' | grep -aoE 'type: 0x[0-9a-f]+ [A-Z_]+ .*ifname: [a-z0-9]+' | sed 's/mid.*//' | sort | uniq -c | tail -8" % IL0)
    wsc = q("awk 'NR>+%d' /var/log/i1905d.log | grep -ac '0x0009\\|0x000c'" % IL0)
    gl = q("awk 'NR>+%d' /var/log/gl-mesh | grep -aiE 'PRECONFIG|adding agent|got valid|invalid format|agent auth|SUCCESS|on_pairing' | tail -4" % GL0)
    st = q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 220").replace("\n"," ")
    topo = "e0:1f:2b" in q("ubus call gl-mesh get_topology 2>/dev/null")
    ba = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
    up = q("ubus list 2>/dev/null|grep -ac gl-mesh") == "1"
    mark = ""
    if "0x0007" in rx: saw7 = True; mark = "  ** 0x0007 SEARCH!"
    print(" +%2ds up=%s crash=%d wsc_new=%s scan=[%s] topo=%s%s" % (20*(i+1), up, ba, wsc, st[:60], topo, mark))
    if rx: print("   RX195: " + rx.replace("\n"," | ")[:240])
    if gl: print("   gl-mesh: " + gl.replace("\n"," | ")[:240])
    IL0 = int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or IL0)
    GL0 = int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or GL0)
    if ba > ba0 or not up:
        print(" !! crash/down -> RE-BLOCK 195")
        q("nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_input 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; /etc/init.d/gl195block start; echo blocked")
        print(q("tail -6 /var/log/gl-mesh")); sys.exit("guard failed; re-blocked")
    if topo: adopted = True; print(" >>> 195 IN GL TOPOLOGY!"); break

print("\n== [3] verdict ==")
tot = q("awk 'NR>0' /var/log/i1905d.log | grep -ac 'RX src: e0:1f:2b'")
print("adopted=%s saw_0x0007=%s | total 195 RX lines (whole log): %s | Beryl crash (baseline %d): %s" % (adopted, saw7, tot, ba0, q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null")))
print("final scan:", q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 200").replace("\n"," "))
print("final topo:", q("ubus call gl-mesh get_topology 2>/dev/null | head -c 200").replace("\n"," "))
if not adopted and saw7:
    print(">>> 195 SEARCH landed but GL did NOT finalize -> the remaining wall is the GL agent-VIE parse gate (invalid format / auth mismatch).")
    print(">>> That is the flash path (4.11.3 MTK image gl-sdk5-mesh) or the onbd_controller shadow patch (flash doc §1b).")
if not adopted and not saw7:
    print(">>> 195 emitted no 0x0007 in 5 min post-boot. i1905 bursts may be sparser; rerun this script in ~15-30 min,")
    print("    or let 195 sit OOB (bursts seen at +3min and +47min after reset) with Beryl's scan cycling - topology check later.")
print("DONE-BOOTBURST")



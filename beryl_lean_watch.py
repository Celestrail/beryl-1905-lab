"""LEAN decisive watch: after user's ethernet refresh, does 195's OOB i1905 search reach Beryl's OPEN gate?
NO zerotouch (403, dead), NO add_nodes (hangs, wrong lever). Just: re-arm registrar + trigger_onbd_scan
+ 90s crash-guarded census of 195 i1905 RX types / gl-mesh adopt lines / onbd_scan_status / get_topology.
The answer is binary: 0x0007 SEARCH from 195 lands + get_topology fills => DONE. Else 0 RX => backhaul cable."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
M195 = "MAC_24"
def q(c, t=40):
    b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()

print("== [1] Beryl re-arm + trigger_onbd_scan ==")
print(q("echo UP=$(ubus list 2>/dev/null|grep -ac gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
        "PRECFG=$(grep -ac LOADED /tmp/preconfig.log 2>/dev/null) GUARD=$(grep -ac INSTALLED /tmp/ffi_guard.log 2>/dev/null)"))
ba0 = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
print("enable_wps:", q("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1|head -1"))
print("trigger_onbd_scan:", q("ubus call gl-mesh trigger_onbd_scan '{}' 2>&1|head -1"))
print("onbd_code:", q("ubus call gl-mesh status 2>/dev/null | grep -aA2 onbd_code | head -3").replace("\n"," ")[:80])
# confirm 195 is OOB-ROOT now
print("195 OOB @18.1:", q("timeout 8 curl -sk -o /dev/null -w '%{http_code}' https://192.168.18.1/login_web_app.cgi 2>/dev/null || echo '(pc-side)'"))

print("\n== [2] 90s crash-guarded adopt watch ==")
IL = int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or "0")
GL = int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or "0")
saw_search = False; adopted = False
for i in range(9):
    time.sleep(10)
    rx = q("awk 'NR>+%d' /var/log/i1905d.log | grep -a 'RX src: e0:1f:2b' | grep -aoE 'type: 0x[0-9a-f]+ [A-Z_]+ .*ifname: [a-z0-9]+' | sed 's/mid.*//' | sort | uniq -c" % IL)
    tx = q("awk 'NR>+%d' /var/log/i1905d.log | grep -ac 'dst: e0:1f:2b'" % IL)
    gl = q("awk 'NR>+%d' /var/log/gl-mesh | grep -aiE 'PRECONFIG|adding agent|got valid|invalid format|authorized|SUCCESS|on_pairing|agent' | grep -av 'subscription\\|amx' | tail -3" % GL)
    st = q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 220").replace("\n"," ")
    topo = "e0:1f:2b" in q("ubus call gl-mesh get_topology 2>/dev/null")
    ba = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
    up = "UP=1" in q("echo UP=$(ubus list 2>/dev/null|grep -ac gl-mesh)")
    if "0x0007" in rx: saw_search = True
    print(" +%2ds: up=%s crash=%d rx=[%s] tx=%s scan=[%s] topo=%s" % (10*(i+1), up, ba, (rx.replace("\n"," | ") or "-")[:150], tx, st[:55], topo))
    if gl: print("      gl-mesh: " + gl.replace("\n"," | ")[:200])
    IL = int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or IL); GL = int(q("wc -l < /var/log/gl-mesh 2>/dev/null") or GL)
    if ba > ba0 or not up:
        print(" !! crash/down -> RE-BLOCK 195")
        q("nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_input 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; /etc/init.d/gl195block start; echo blocked")
        print(q("tail -5 /var/log/gl-mesh")); sys.exit("guard failed; re-blocked")
    if topo: adopted=True; print(" >>> 195 IN GL TOPOLOGY!"); break

print("\n== [3] final ==")
print("saw 0x0007 SEARCH from 195: %s | adopted: %s | Beryl crash (0..%d): %s" % (saw_search, adopted, q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null")))
print("onbd_scan_status now:", q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 200").replace("\n"," "))
print("get_topology now:", q("ubus call gl-mesh get_topology 2>/dev/null | head -c 200").replace("\n"," "))
if not saw_search and not adopted:
    print("\n>>> 195's OOB i1905 search is NOT reaching Beryl (0 RX). After your ethernet refresh, 195 OOB-@18.1 but its BACKHAUL")
    print("    cable is on the PC 18.x, not Beryl's eth1/radio. For adoption: plug 195's WAN/backhaul cable into Beryl eth1,")
    print("    OR let 195 associate to Beryl's backhaul BSS wirelessly, so its i1905 search crosses into Beryl's monitored iface.")
print("DONE-LEAN")


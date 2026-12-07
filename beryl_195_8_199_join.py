"""OPTION 1 decisive step: reach 195 at its current LAN IP (8.199), re-arm it as a beacon joiner,
and observe whether Beryl's onboarding scan flips from 'failed' to a candidate for e0:1f:2b.
Also: strings-check direct_candidate_allowed nature in onbd_controller.lua + topology.lua.
This decides whether the GL gate needs a code patch at all.
Read-mostly on Beryl; 195 web actions are its own OOB (reversible). gl-mesh stays stable (guard)."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
b = BerylSSH()
def q(cmd, t=60):
    rc,o,e = b.run(cmd, timeout=t); return (o or "").strip()

print("== [1] direct_candidate_allowed nature (does it key on UCI/factory_mac or OUI?) ==")
# strings around the gate in both files
for f in ["onbd_controller.lua","topology.lua"]:
    p = "/usr/local/lib/lua/5.4/gl/mesh/"+f
    print("-- %s --" % f)
    print(q("strings '%s' 2>/dev/null | grep -aiE 'direct_candidate|candidate|factory_mac|preconfig|whitelist|white_list|allowed|gl-mesh|gl_black' | sort -u | head -25" % p, 40))

print("\n== [2] Beryl scan state baseline ==")
print("onbd_scan_status:", q("ubus call gl-mesh onbd_scan_status '{}' 2>&1 | head -c 200", 40))
print("i1905d 195 RX now:", q("tail -50 /var/log/i1905d.log 2>/dev/null | grep -ac 'RX src: e0:1f:2b'", 40))

print("\n== [3] reach 195 @ its LAN IP, re-arm joiner ==")
# find current 195 admin IP from ARP/leases
leases = q("grep -aiE 'e0:1f:2b' /tmp/.leases/dnsmasq.leases 2>/dev/null", 40)
print("195 leases:", leases or "(none in dnsmasq - using ARP 8.199)")
# candidate IPs to try for 195 admin web (443)
import socket
def open443(ip):
    try:
        s=socket.socket(socket.AF_INET,socket.SOCK_STREAM); s.settimeout(0.6)
        s.connect((ip,443)); s.close(); return True
    except Exception: return False
# gather likely 195 admin IPs: from ARP
arp = q("ip neigh 2>/dev/null | grep -aiE 'e0:1f:2b' ", 40)
print("ARP 195:", arp or "(none)")
ipset = set()
for tok in arp.replace('\n',' ').split():
    if tok.count('.')==3 and tok.startswith("192.168"): ipset.add(tok)
for extra in ["192.168.8.199","192.168.8.195","192.168.8.227","192.168.8.212"]:
    ipset.add(extra)
live = [ip for ip in sorted(ipset) if open443(ip)]
print("195 admin-web candidates open on :443:", live or "(none live now)")

armed=False
for ip in live:
    try:
        w = Beacon2(ip, "admin", PW); d=w.login()
        if isinstance(d,dict) and "sid" in d:
            chk=w.get("login_app.cgi?chk")
            print("   %s login serial=%s onboard=%s gwstatus=%s" % (ip, chk.get("gwsnum"), chk.get("onboard"), chk.get("gwstatus")))
            if chk.get("gwsnum")!="ALCLB2A55934":
                print("     (not 195, skip)"); continue
            wm = w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
            ri = w.get("mesh_status_web_app.cgi").get("root_info")
            print("   195 @%s workMode=%s root_info=%s" % (ip, wm, json.dumps(ri)[:160]))
            # re-arm joiner: demote to AP_Bridge if root, then start zerotouch
            if (wm or "").upper() in ("RGW","ROOT","") or "ROOT" in json.dumps(ri).upper():
                r=w.s.post(w.base+"/whw_beacon_mode_app_web_app.cgi", data=("csrf_token=%s&act=setWorkMode&brEnable=1"%w.token), timeout=15)
                print("   demote -> %d %s" % (r.status_code, r.text.strip()[:90]))
                time.sleep(5)
            zt=w.get("whw_zerotouchonb_status_app.cgi")
            print("   zerotouch status:", json.dumps(zt)[:200])
            for body in ["act=start&gmode=start","gmode=start","act=start"]:
                r2=w.s.post(w.base+"/whw_zerotouchonb_app.cgi", data=("csrf_token=%s&%s"%(w.token,body)), timeout=15)
                t=r2.text.strip()
                print("   zerotouch %-20s -> %d %s" % (body, r2.status_code, t[:110]))
                if r2.status_code==200 and "403" not in t and '"result":-1' not in t:
                    armed=True; print("   >>> joiner armed on %s"%ip); break
            if armed: break
    except Exception as e:
        print("   %s: %s" % (ip, str(e)[:60]))

print("\n== [4] Beryl scan watch 90s (did it flip failed->candidate?) ==")
b2 = BerylSSH()
def q2(cmd,t=60):
    rc,o,e=b2.run(cmd,timeout=t); return (o or "").strip()
for i in range(9):
    time.sleep(10)
    st = q2("ubus call gl-mesh onbd_scan_status '{}' 2>&1 | head -c 200", 40)
    rx = q2("tail -60 /var/log/i1905d.log 2>/dev/null | grep -ac 'RX src: e0:1f:2b'", 40)
    gl = q2("grep -aiE 'onboarding scan|adding agent|candidate|got valid|invalid format' /var/log/gl-mesh 2>/dev/null | tail -2", 40)
    print("  +%2ds: 195_RX=%s scan=%s" % (10*(i+1), rx, st.replace("\n"," ")[:80]))
    if gl: print("         gl-mesh: %s" % gl.replace("\n"," | ")[:200])
    if "failed" not in st and "[]" not in st:
        print("  >>> SCAN NO LONGER EMPTY/FAILED - candidate appearing!"); break
b2.close()
b.close()
print("\n== verdict ==")
print("if 195 now emits i195 VIE and Beryl accepts -> adoption proceeds, no code patch needed.")
print("if 195 emits but Beryl log says 'invalid format agent scan vie' -> THAT is the OUI gate to patch (1B-Patch).")
print("if 195 still silent -> its joiner side is the blocker (re-check 195 mode / PBC).")
print("DONE")


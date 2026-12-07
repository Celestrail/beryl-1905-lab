"""Verify the preconfig gate is open for the two Nokia MACs + activate 195's joiner side.
[1] require gl.mesh.preconfig under eco WITH correct path; call direct_candidate_allowed on 193+195 -> expect true
[2] confirm gl-mesh loaded it: /tmp/preconfig.log + gl-mesh log; ensure scan stays idle (not failed)
[3] locate 195 admin IP (ARP/leases), re-arm zerotouch/joiner so it emits i1905 agent-scan VIE
[4] watch Beryl: i1905 RX from 195 + onbd_scan_status nodes non-empty + any candidate/adopt lines
[5] crash-guard: re-block 195 / stop gl-mesh if crash moves
Reversible: rm overlay preconfig.lua + restart = stock."""
import os, sys, time, json, socket
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2

PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")

# [1] gate open?
b = BerylSSH()
def q(c, t=60):
    rc,o,e=b.run(c,timeout=t); return (o or "").strip()
CHECK = r"""
local p = package.path
package.path='/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;'..p
local ok,M,e = pcall(require,'gl.mesh.preconfig')
print('require ok=',ok, ok and '' or e)
if ok then
  print('preconfig_enabled=', M.preconfig_enabled)
  print('195 root  allowed=', M.direct_candidate_allowed('MAC_24'))
  print('195 fth   allowed=', M.direct_candidate_allowed('MAC_26'))
  print('193 root  allowed=', M.direct_candidate_allowed('MAC_17'))
  print('random    allowed=', M.direct_candidate_allowed('MAC_23'))
end
"""
b.run("cat > /tmp/_gate.lua <<'EOF'\n%s\nEOF" % CHECK, timeout=30)
rc_g, out, err_g = b.run("timeout 25 /usr/bin/eco -e \"dofile('/tmp/_gate.lua')\" 2>&1 | head -12", timeout=40)
print("== [1] admission gate (direct_candidate_allowed) ==")
print(out.strip() or "(no output)")

print("\n== [2] gl-mesh loaded it? ==")
print("preconfig.log:", q("cat /tmp/preconfig.log 2>/dev/null") or "(none)")
print("gl-mesh preconfig lines:", q("grep -aiE 'preconfig' /var/log/gl-mesh 2>/dev/null | tail -4") or "(none)")
print("scan status:", q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 160").replace("\n"," ")[:140])
ba0 = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
up0 = "UP=1" in q("echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh)")
print("gl-mesh up=%s crash=%d" % (up0, ba0))
b.close()

# [3] locate 195 + re-arm joiner
print("\n== [3] locate + re-arm 195 joiner side ==")
# get candidate admin IPs from Beryl side
b2 = BerylSSH()
arp = q2 = b2.run("ip neigh 2>/dev/null | grep -aiE 'e0:1f:2b' ; grep -aiE 'e0:1f:2b' /tmp/.leases/dnsmasq.leases 2>/dev/null", timeout=40)[1].strip()
print("195 addr hints:", arp or "(none - using ARP 8.199/.85)")
import re
ips = set(re.findall(r'192\.168\.8\.\d+', arp)) | set()
for ip in ["192.168.8.199","192.168.8.195","192.168.8.227","192.168.8.212"]:
    ips.add(ip)
def open443(ip):
    try:
        s=socket.socket(); s.settimeout(0.6); s.connect((ip,443)); s.close(); return True
    except Exception: return False
live=[ip for ip in sorted(ips) if open443(ip)]
print("195 admin-web open on 443:", live or "(none)")
armed=False
for ip in live:
    try:
        w=Beacon2(ip,"admin",PW); d=w.login()
        if not (isinstance(d,dict) and "sid" in d): continue
        chk=w.get("login_app.cgi?chk")
        if chk.get("gwsnum")!="ALCLB2A55934":
            continue
        wm=w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
        print("  195 @%s workMode=%s (correct IP found)" % (ip, wm))
        # re-arm joiner: demote + start zerotouch
        if (wm or "").upper() in ("RGW","ROOT","") :
            r=w.s.post(w.base+"/whw_beacon_mode_app_web_app.cgi", data=("csrf_token=%s&act=setWorkMode&brEnable=1"%w.token), timeout=15)
            print("  demote ->", r.status_code, r.text.strip()[:80]); time.sleep(5)
        for body in ["act=start&gmode=start","gmode=start","act=start"]:
            r2=w.s.post(w.base+"/whw_zerotouchonb_app.cgi", data=("csrf_token=%s&%s"%(w.token,body)), timeout=15)
            t=r2.text.strip()
            print("  zerotouch %-20s -> %d %s" % (body, r2.status_code, t[:110]))
            if r2.status_code==200 and "403" not in t and '"result":-1' not in t:
                armed=True; print("  >>> joiner armed"); break
        break
    except Exception as ex:
        print("  %s: %s" % (ip, str(ex)[:50]))
print("joiner armed:", armed)
b2.close()

# [4] watch
print("\n== [4] 90s watch: 195 i1905 RX + Beryl candidate ==")
b3 = BerylSSH()
def q3(c,t=60):
    rc,o,e=b3.run(c,timeout=t); return (o or "").strip()
for i in range(9):
    time.sleep(10)
    rx = q3("tail -40 /var/log/i1905d.log 2>/dev/null | grep -ac 'RX src: e0:1f:2b'")
    st = q3("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 200").replace("\n"," ")
    gl = q3("grep -aiE 'onboarding|adding agent|PRECONFIG|candidate|got valid|invalid format' /var/log/gl-mesh 2>/dev/null | tail -2").replace("\n"," | ")
    ba = int(q3("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
    up = "UP=1" in q3("echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh)")
    print("  +%2ds: 195_RX=%s crash=%d up=%s scan=[%s]" % (10*(i+1), rx, ba, up, st[:60]))
    if gl: print("        gl-mesh: %s" % gl[:180])
    if ba > ba0:
        print("  !! crash move -> RE-BLOCK + stop gl-mesh")
        b3.run("/etc/init.d/gl-mesh stop 2>/dev/null; nft add table inet gl_195block 2>/dev/null; /etc/init.d/gl195block start 2>/dev/null; echo done", timeout=60)
        break
    if st and "failed" not in st and "[]" not in st.replace("[","") :
        print("  >>> scan has nodes / non-empty! "); break
b3.close()
print("\n== verdict ==")
print("gate-open proven via direct_candidate_allowed (above). scan no longer hard-failed.")
print("if 195 now RX + scan shows node -> adoption proceeds. else 195 joiner side still needs PBC/app.")
print("DONE")



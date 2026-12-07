"""ADOPTION DIAGNOSIS: why cntr_add_node stalls + which controller actually owns 195's join.
[1] onbd_controller.lua:300-360 source (the cntr_add_node function) - what it checks before WSC
[2] gl-mesh onboarding state: cntr pubkey presence, onbd_code, is 195 a known GL candidate?
[3] OPEN prplmesh/beerocks controller: is 195 seen as a beerocks agent? fronthaul assoc?
[4] iw station / BSS: is 195's fronthaul MAC associated to ANY Beryl BSS (5G backhaul 'Jim'?)
[5] 195 i1905: does it emit 0x0009/0x000c ever, or only topology? (joiner-side behavior)
[6] 195's own view: what does IT think the mesh root is? (its OOB web root_info now that it's on LAN)
Read-only; gl-mesh stable under guard, no state changes."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
import paramiko

HOST, USER, GLPW = "192.168.8.1", "root", os.environ.get("GLPW", "__GLPW__")

def connect():
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    return c
def run(c, cmd, t=90):
    ch = c.get_transport().open_session(); ch.settimeout(t); ch.exec_command(cmd)
    out=b""
    while True:
        try:
            d = ch.recv(1<<20)
        except Exception:
            break
        if d: out+=d
        elif ch.exit_status_ready(): break
    return out.decode(errors="replace")

c = connect()
print("== [1] onbd_controller.lua:300-360 (cntr_add_node) ==")
OC = "/usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua"
# the on-disk module; read the function around line 331
print(run(c, "sed -n '300,360p' %s 2>/dev/null" % OC, 60))
print("\n== [2] gl-mesh onboarding / cntr state ==")
print(run(c, "ubus call gl-mesh status 2>/dev/null | grep -aA30 '\"onbd\"\\|onbd_code\\|cntr\\|pubkey\\|joiner' | head -40", 60).replace("\n"," ")[:600])
print("\n== [3] OPEN prplmesh/beerocks controller ==")
print(run(c, "ls /usr/bin/beerocks* /usr/bin/prplmesh* 2>/dev/null; "
             "echo '--- beerocks agent list (if ubus) ---'; "
             "ubus list 2>/dev/null | grep -aiE 'beerocks|prplmesh|mesh' ; "
             "echo '--- fronthaul/sta ---'; iw station 2>/dev/null | grep -iB6 'e0:1f:2b' | head -30", 60))
print("\n== [4] Beryl BSS + is 195 fronthail associated anywhere? ==")
print(run(c, "for b in ra0 ra1 ra2 ra3; do echo \"-- $b --\"; iw dev $b scan 2>/dev/null | grep -aiE 'SSID|e0:1f:2b' | head -3; done; "
             "echo '--- iw station all ---'; iw station 2>/dev/null | grep -aE 'Station|e0:1f:2b' | head", 60))
print("\n== [5] 195 i1905 behavior (whole log, 0x0009/0x000c + type counts) ==")
print(run(c, "grep -a 'e0:1f:2b' /var/log/i1905d.log | grep -aoE 'type: 0x[0-9a-f]+ [A-Z_]+' | sort | uniq -c | sort -rn; "
             "echo '--- any WSC ---'; grep -ac '0x0009\\|0x000c' /var/log/i1905d.log", 60))
print("\n== [6] 195's own OOB web (on-LAN now) - root_info ==")
c.close()
# 195 web on 8.x - it took 8.227 last sweep; try a few
from nokia_beacon2 import Beacon2
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
for ip in ["192.168.8.227","192.168.8.195","192.168.8.199","192.168.18.1"]:
    try:
        w = Beacon2(ip, "admin", PW); d = w.login()
        if isinstance(d,dict) and "sid" in d:
            chk = w.get("login_app.cgi?chk")
            if chk.get("gwsnum")=="ALCLB2A55934":
                print("195 @%s: onboard=%s gwstatus=%s workMode=%s" % (ip, chk.get("onboard"), chk.get("gwstatus"),
                      w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")))
                print("   root_info:", json.dumps(w.get("mesh_status_web_app.cgi").get("root_info"))[:300])
                zt = w.get("whw_zerotouchonb_status_app.cgi")
                print("   zerotouch:", json.dumps(zt)[:300])
                break
    except Exception as e:
        print("195 @%s: %s" % (ip, str(e)[:50]))
print("DONE-DIAG")



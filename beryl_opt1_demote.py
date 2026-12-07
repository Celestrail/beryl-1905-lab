"""OPTION 1 — overlay onboarding surgery, step 1: decisive recon + operational demote.
Answers: 195 post-reset root_info/workMode (standalone ROOT vs joiner?), zerotouch, onbd_controller
module facts (bytecode? load path? the finalization gate), 195 current i1905 type census.
Then if 195 is standalone-ROOT: demote to beacon-joiner (act=setWorkMode&brEnable=1) + re-arm Beryl.
All reversible; gl-mesh stable under guard (crash=0). No 195 block change unless a crash move."""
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
        try: d=ch.recv(1<<20)
        except Exception: break
        if d: out+=d
        elif ch.exit_status_ready(): break
    return out.decode(errors="replace")

c=connect()
print("== [0] gl-mesh + guard state ==")
print(run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
            "GUARDL=$(wc -l < /tmp/ffi_guard.log 2>/dev/null) SKIPS=$(grep -ac SKIPPED /tmp/ffi_guard.log 2>/dev/null)", 40).strip())

print("\n== [1] onbd_controller module facts ==")
print(run(c, "xxd -l 8 /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua 2>/dev/null | head -1", 40).strip())
print("overlay gl/mesh dir now:", run(c, "ls -la /overlay/upper/usr/local/lib/lua/5.4/gl/mesh/ 2>/dev/null", 40).strip())
# strings around the completion path
print("onbd_controller strings (completion/gate):", run(c,
   "strings /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua 2>/dev/null | "
   "grep -aiE 'cntr_add|cntr_set|add_vie|wsc|WSC|pair|join|complete|associate|fronthaul|beacon|code|OUI_TYPE|AGENT|scan|foreign|allowed|gate' | sort -u | head -40", 40).strip())
# confirm the runtime actually loads the flat opkg path (package.path in the gl-mesh process)
print("gl-mesh runtime LUA_PATH/package.path:", run(c,
   "for p in /proc/[0-9]*; do cmd=$(tr -d '\\0' < $p/cmdline 2>/dev/null); case \"$cmd\" in *gl-mesh*) "
   "echo 'pid ${p#/proc/}'; cat $p/environ 2>/dev/null | tr '\\0' '\\n' | grep -aiE 'LUA_PATH|LUA_CPATH' || echo '(no LUA_PATH env -> default)'; break;; esac; done", 40).strip())

print("\n== [2] 195 i1905 census (who's talking, which types) ==")
print(run(c, "grep -a 'e0:1f:2b' /var/log/i1905d.log | grep -aoE '(RX|TX) src: [0-9a-f:]{17} .*type: 0x[0-9a-f]+ [A-Z_]+' | "
             "sed 's/mid.*//; s/flag.*//' | awk '{print $1, $2, $11, $12}' | sort | uniq -c | sort -rn | head -12", 40).strip())
print("WSC frame count:", run(c, "grep -ac '0x0009\\|0x000c' /var/log/i1905d.log", 40).strip())

print("\n== [3] 195 post-reset web state ==")
found=None
for ip in ["192.168.8.227","192.168.8.195","192.168.8.199","192.168.18.1"]:
    try:
        w = Beacon2(ip, "admin", PW); d=w.login()
        if isinstance(d,dict) and "sid" in d:
            chk=w.get("login_app.cgi?chk")
            if chk.get("gwsnum")=="ALCLB2A55934":
                found=(ip,w); break
    except Exception:
        continue
if not found:
    print("195 web not reachable at known IPs -> it's on Beryl's LAN but admin web moved; i1905 joiner side still testable")
else:
    ip,w = found
    wm = w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
    ri = w.get("mesh_status_web_app.cgi").get("root_info")
    chk = w.get("login_app.cgi?chk")
    print("195 @%s workMode=%s root_info=%s onboard=%s gwstatus=%s" % (ip, wm, json.dumps(ri)[:180], chk.get("onboard"), chk.get("gwstatus")))
    zt = w.get("whw_zerotouchonb_status_app.cgi")
    print("   zerotouch:", json.dumps(zt)[:220])
    # operational demote if standalone root / RGW
    if (wm or "").upper() in ("RGW","ROOT","AP","") or "ROOT" in json.dumps(ri).upper():
        print("   >>> 195 is standalone-root -> demoting to beacon-joiner (act=setWorkMode&brEnable=1)")
        r = w.s.post(w.base + "/whw_beacon_mode_app_web_app.cgi",
                     data=("csrf_token=%s&act=setWorkMode&brEnable=1" % w.token), timeout=15)
        print("   demote -> %d %s" % (r.status_code, r.text.strip()[:120]))
        time.sleep(6)
        print("   workMode now:", w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
        # trigger zerotouch start now (joiner side)
        for body in ["act=start&gmode=start","gmode=start","act=start"]:
            r2 = w.s.post(w.base + "/whw_zerotouchonb_app.cgi", data=("csrf_token=%s&%s"%(w.token,body)), timeout=15)
            t=r2.text.strip()
            print("   zerotouch %-22s -> %d %s" % (body, r2.status_code, t[:120]))
            if r2.status_code==200 and "403" not in t and '"result":-1' not in t:
                print("   >>> zerotouch accepted:", t[:160]); break

print("\n== [4] re-arm Beryl registrar ==")
print(run(c, "ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -2; "
             "ubus call gl-mesh trigger_onbd_scan '{}' 2>&1 | head -1; "
             "ubus call gl-mesh status 2>/dev/null | grep -aA3 onbd_code | head -4", 40).strip())
ba0 = int(run(c, "grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")
c.close()

print("\n== [5] 120s crash-guarded join watch ==")
for i in range(12):
    time.sleep(10)
    try: c=connect()
    except Exception: print("  +%2ds ssh blip"% (10*(i+1))); continue
    gl = run(c, "awk 'NR>0' /var/log/gl-mesh | grep -aiE 'adding agent|add nodes|PRECONFIG|on_pairing|SUCCESS|associat' | tail -3" % 0, 40).strip()
    wsc = run(c, "grep -ac '0x0009\\|0x000c' /var/log/i1905d.log", 40).strip()
    iw = run(c, "iw station 2>/dev/null | grep -c 'e0:1f:2b'", 40).strip()
    topo = "e0:1f:2b" in run(c, "ubus call gl-mesh get_topology 2>/dev/null", 40)
    ba = int(run(c, "grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")
    up = "UP=1" in run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh)", 40)
    print("  +%2ds: crash=%d up=%s wsc_total=%s assoc=%s topo195=%s %s" % (10*(i+1), ba, up, wsc, iw, topo, ("GL: "+gl[:140]) if gl else ""))
    if ba > ba0 or not up:
        print("  !! crash move -> RE-BLOCK"); 
        run(c, "nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_input 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; nft add rule inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; /etc/init.d/gl195block start; echo reblocked", 40)
        c.close(); sys.exit("guard failed; re-blocked")
    if topo:
        print("  >>> 195 IN TOPOLOGY"); print(run(c,"ubus call gl-mesh get_topology 2>/dev/null|head -c 400",40).strip())
        c.close(); break
    c.close()

print("\n== verdict ==")
print("if join completed: option 1 (overlay + operational demote) SUCCEEDED - no code patch needed")
print("if WSC out but no assoc/topology: author onbd_controller.lua overlay patch (1B) next")
print("DONE-OPT1-STEP1")




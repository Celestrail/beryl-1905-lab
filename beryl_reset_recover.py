"""RECOVER + FINISH the reset-adopt (195 just factory-reset; OOB window open NOW).
[A] Beryl reachability (retries): gl-mesh UP, crash count (guard v2 must hold at 0),
    i1905d 195 burst lines since mark=233 (SEARCH 0x0007 / WSC 0x0009 / Beryl 0x0008 replies),
    gl-mesh adopt lines since mark=119
[B] bounded sweep for 195 web (443): 8.195, 8.199, 18.1, 18.4 + a quick 8.x sweep (odd subset)
[C] if 195 web found: root_info/workMode/onboard; zerotouch status; fire zerotouch writer
    (OOB window -> not 403) with Beryl as the add-beacon target
[D] 90s watch: 0x0009 WSC / topology; crash-guard re-blocks 195 on any crash move
Reversible."""
import os, sys, time, json, socket, threading
sys.path.insert(0, os.getcwd())
import paramiko
from nokia_beacon2 import Beacon2

HOST, USER, GLPW = "192.168.8.1", "root", os.environ.get("GLPW", "__GLPW__")
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
M195 = "MAC_24"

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

REBLOCK = ("nft add table inet gl_195block 2>/dev/null; "
 "nft add chain inet gl_195block filter_input '{ type filter hook input  priority filter; }' 2>/dev/null; "
 "nft add rule  inet gl_195block filter_input  'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; "
 "nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; "
 "nft add rule  inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; "
 "/etc/init.d/gl195block start 2>/dev/null; echo re-blocked")

print("== [A] Beryl recovery ==")
ok=False
for k in range(5):
    try:
        c=connect()
        out = run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) "
                     "CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null)", 40)
        ok=True; break
    except Exception as e:
        print("ssh retry %d: %s" % (k+1, str(e)[:70])); time.sleep(4)
if not ok:
    print("BERYL UNREACHABLE - cannot proceed safely"); sys.exit(0)
ba0 = int(out.split("CRASH=")[1].split()[0])
print("Beryl:", out.strip(), "(guard v2: crash should stay 0)")
IL = int(run(c, "wc -l < /var/log/i1905d.log 2>/dev/null", 40).strip() or "0")
GL = int(run(c, "wc -l < /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")
burst = run(c, "awk 'NR>233' /var/log/i1905d.log | grep -a 'e0:1f:2b' | grep -aoE '(RX|TX) src: [0-9a-f:]+ dst: [0-9a-f:]+ .*type: 0x[0-9a-f]+ [A-Z_]+' | tail -12", 40)
print("195 i1905 since reset (burst catch):")
print(burst.strip() or "  (none yet - 195 not beaming i1905 on Beryl's segment yet)")
glx = run(c, "awk 'NR>119' /var/log/gl-mesh | grep -aiE 'adding agent|add nodes|PRECONFIG|SUCCESS|cntr_add|on_pairing' | tail -5", 40)
print("gl-mesh adopt lines:", glx.strip() or "(none)")
code = run(c, "ubus call gl-mesh status 2>/dev/null | grep -aA3 'onbd_code' | head -4", 40)
print("onbd_code:", code.strip().replace("\n"," ")[:100])
c.close()

print("\n== [B] bounded 195 web sweep ==")
def probe(ipport):
    try:
        s=socket.socket(socket.AF_INET, socket.SOCK_STREAM); s.settimeout(0.5)
        s.connect(ipport); s.close(); return True
    except Exception: return False
cands = ["192.168.8.195","192.168.8.199","192.168.8.193","192.168.18.1","192.168.18.4"]
found=[]
for ip in cands:
    if probe((ip,443)): found.append(ip)
if not found:
    # quick odd sweep of 8.x (fronthaul DHCP from Beryl)
    threads=[]
    res={}
    def sw(ip):
        res[ip]=probe((ip,443))
    for i in list(range(1,255)):
        t=threading.Thread(target=sw,args=("192.168.8.%d"%i,)); t.start(); threads.append(t)
        if len(threads)>=250:
            for t in threads: t.join(8); threads=[]
    for t in threads: t.join(8)
    found=[ip for ip,v in res.items() if v]
    # exclude Beryl itself
    found=[f for f in found if f!="192.168.8.1"]
print("195 web candidates: %s" % (sorted(found)[:10] or "(none)"))

print("\n== [C] 195 OOB window: state + zerotouch ==")
tgt=None
for ip in (found or cands):
    try:
        w = Beacon2(ip, "admin", PW)
        d = w.login()
        if isinstance(d, dict) and "sid" in d:
            chk = w.get("login_app.cgi?chk")
            print("  %s login OK serial=%s onboard=%s gwready=%s" % (ip, chk.get("gwsnum"), chk.get("onboard"), chk.get("gwready")))
            if chk.get("gwsnum") in ("ALCLB2A55934", None):
                tgt = (ip, w)
                break
    except Exception:
        continue
if not tgt:
    print("  195 web not reachable/identified -> waiting for i1905 burst only (still can join via L2)")
else:
    ip, w = tgt
    print("  workMode:", w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode"))
    ms = w.get("mesh_status_web_app.cgi")
    print("  root_info:", json.dumps(ms.get("root_info"))[:240])
    stz = w.get("whw_zerotouchonb_status_app.cgi")
    print("  zerotouch status:", json.dumps(stz)[:240])
    print("  >> firing zerotouch writer (OOB window; Beryl serial a2831544f5fdb6ed as add-beacon):")
    for body in ["act=start&gmode=start", "gmode=start", "act=start&addbeacon=1"]:
        r = w.s.post(w.base + "/whw_zerotouchonb_app.cgi", data=("csrf_token=%s&%s" % (w.token, body)), timeout=15)
        print("   zerotouch %-28s -> %d %s" % (body, r.status_code, r.text.strip()[:140]))
        if r.status_code == 200 and "403" not in r.text and '"result":-1' not in r.text:
            print("   >>> accepted:", r.text.strip()[:200]); break
    time.sleep(5)
    print("  root_info after:", json.dumps(w.get("mesh_status_web_app.cgi").get("root_info"))[:240])

print("\n== [D] 90s final watch ==")
adopted=False
for i in range(9):
    time.sleep(10)
    c=connect()
    rx = run(c, "awk 'NR>+%d' /var/log/i1905d.log | grep -a 'e0:1f:2b' | grep -aoE 'type: 0x[0-9a-f]+ [A-Z_]+' | sort | uniq -c" % IL, 40)
    wsc = int(run(c, "awk 'NR>+%d' /var/log/i1905d.log | grep -ac '0x0009'" % IL, 40).strip() or "0")
    topo = "e0:1f:2b" in run(c, "ubus call gl-mesh get_topology 2>/dev/null", 40)
    ba = int(run(c, "grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", 40).strip() or "0")
    up = "UP=1" in run(c, "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh)", 40)
    line = "  +%2ds: crash=%d up=%s wsc=%s topo195=%s" % (10*(i+1), ba, up, wsc, topo)
    if rx.strip(): line += " i1905: " + rx.strip().replace("\n"," | ")[:180]
    print(line)
    if ba > ba0 or not up:
        print("  !! crash move -> RE-BLOCK")
        print(run(c, REBLOCK, 40).strip()); c.close()
        print("guard failed under reset-adopt traffic; re-blocked."); sys.exit(0)
    IL = int(run(c, "wc -l < /var/log/i1905d.log 2>/dev/null", 40).strip() or IL)
    if topo:
        adopted=True
        print("  >>> 195 IN GL TOPOLOGY")
        break
    c.close()

print("\n== verdict ==")
if adopted:
    c=connect()
    print("GL TOPOLOGY:", run(c, "ubus call gl-mesh get_topology 2>/dev/null | head -c 600", 40).strip()[:500])
    c.close()
    print(">>> 195 ADOPTED - verify 5-min hold next")
else:
    print("no topology yet. Guard held (crash=%d). 195 burst/WSC status above decides next move." % ba0)
    print("   if 195 emitted 0x0007 but no 0x0009: registrar layer gap -> flash workstream (retry child)")
    print("   if no 195 i1905 at all: 195 still sitting OOB-ROOT on its own segment -> check cabling / OOB subnet")
print("DONE-RECOVER")




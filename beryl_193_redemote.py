"""Re-demote 193 to Beryl's LAN (joiner), then check whether Beryl's i1905d now RXes 193.
Topology: Beryl(root) <- 193(joiner, Beryl down-port) <- 195(193 down-port)."""
import os, sys, time, json, hashlib, re
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
import gl_router as G

print("== [1] 193 current state @ 28.1 ==")
n = Beacon2("192.168.28.1", "admin", "__NOKIA_UI_PASS__")
ok = n.login()
print("login:", "OK" if ok else "FAIL")
if ok:
    st = n.get("main_web_app.cgi") or {}
    print("workMode:", st.get("workMode"), "| gatewayrdy:", json.dumps(st.get("gatewayrdy")))
    # read csrf token for the writer
    csrf = re.search(r'csrf_token=([A-Za-z0-9]+)', st.get("_raw","")) if "_raw" in st else None
    if not csrf:
        try:
            r = n.s.get("https://192.168.28.1/index_app.cgi", timeout=12)
            m = re.search(r'csrf_token=([A-Za-z0-9]+)', r.text)
            csrf = m.group(1) if m else None
        except Exception:
            pass
    print("csrf:", csrf)
    if csrf:
        print("== [2] [CODE] demote 193: setWorkMode brEnable=1 ==")
        r = n.s.post("https://192.168.28.1/whw_beacon_mode_app.cgi",
                     data={"csrf_token": csrf, "act": "setWorkMode", "brEnable": "1"}, timeout=20)
        print(r.status_code, r.text[:120])
        time.sleep(5)
        # 193 should rehome to Beryl's LAN 8.x - probe where it lands
        for ip in ("192.168.8.193", "192.168.8.195", "192.168.28.1"):
            try:
                nn = Beacon2(ip, "admin", "__NOKIA_UI_PASS__")
                o = nn.login()
                if o:
                    s2 = nn.get("main_web_app.cgi") or {}
                    print("   193 live @", ip, "workMode:", s2.get("workMode"), "serial:", s2.get("serialNo"))
            except Exception:
                pass

print("== [3] give Beryl's i1905d 60s to notice, then check RX ==")
time.sleep(60)
b = BerylSSH()
def run(name, cmd, t=40):
    rc, out, err = b.run(cmd, timeout=t)
    print("==== %s ====" % name)
    print(out if out.strip() else "(empty)")
    if err.strip(): print("ERR:", err[:250])
    print()

run("[3a] i1905d RX of beacon families since 19:20",
    "awk -F' ' '$1\" \"$2 >= \"2026/12/05 19:20:00\"' /var/log/i1905d.log 2>/dev/null | grep -iE 'RX' | tail -15; echo '--- all RX total:'; grep -ci 'RX' /var/log/i1905d.log")
run("[3b] backhaul-BSS / AccessPolicy loop back?",
    "logread | grep -iE 'backhaul BSS|AccessPolicy' | tail -5; grep -iE 'backhaul BSS|AccessPolicy' /var/log/i1905d.log 2>/dev/null | tail -3")
run("[3c] discovery TX still on all 4 ifaces?",
    "tail -300 /var/log/i1905d.log | grep -E 'ifname: ' | sed -E 's/.*ifname: //' | sort | uniq -c")
run("[3d] i1905d log tail", "tail -8 /var/log/i1905d.log")
# RPC wpslist
try:
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
    h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
    ws = G.rpc("call", [sid, "mesh", "get_wps_status", {}]).get("result", {})
    st = G.rpc("call", [sid, "mesh", "get_status", {}]).get("result", {}).get("status", {})
    print("== [4] wpslist / status ==")
    print(json.dumps(ws.get("wpslist", []))[:400])
    print("onbd_scan_status:", st.get("onbd_scan_status"), "| node_add_status:", st.get("node_add_status"))
except Exception as e:
    print("RPC err:", str(e)[:150])
b.close()
print("DONE")


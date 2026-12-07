"""One decisive snapshot: does 193 have an IPv4 on our subnet + reachable mgmt? Is the PC still
bridged through 193? Does Beryl's GL controller now list 193?  No method-name thrash. 195 untouched.
"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa
import gl_router as G, hashlib  # noqa
from nokia_beacon2 import Beacon2  # noqa

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
b = BerylSSH()

def run(name, cmd, timeout=30):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s ====" % name)
    print(out if out.strip() else "(empty)")
    if err.strip():
        print("ERR:", err[:160])
    print()
    return out

# 1) 193's L3 presence on Beryl: arp v4 + dhcp log for its MAC family
run("193_arp_dhcp",
    "ip -o neigh 2>/dev/null | grep -i 'MAC_17'; "
    "echo ---dhcp---; logread 2>/dev/null | grep -i 'dnsmasq-dhcp' | grep -iE 'ac:8f:a9' | tail -6; "
    "echo ---all-beacon-neigh---; ip -o neigh 2>/dev/null | grep -iE 'ac:8f:a9|e0:1f:2b'")

# 2) Is the PC still up on Beryl LAN (i.e. 193 transparent-bridging its cable)?
run("pc_path", "ip -o neigh 2>/dev/null | grep -iE 'MAC_29'; "
               "logread 2>/dev/null | grep -i 'dnsmasq-dhcp' | grep -i 'MAC_29' | tail -3")

# 3) Beryl i1905d count + GL controller candidate list (does 193 show up as adoptable?)
run("i1905_count", "/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | grep -oE 'Agents connected.: [0-9]+'")

# 4) GL EasyMesh candidate list via RPC (authoritative 'can I adopt this?')
try:
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
    h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
    wl = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
    print("==== GL EasyMesh wpslist (adoptable candidates) ====")
    for e in (wl.get("result", {}).get("wpslist", [])):
        print("   ", e.get("mac"), e.get("node_name"), "status=", e.get("status"))
    print("   193 present:", any("ac:8f:a9" in (e.get("mac","") or "") for e in wl.get("result", {}).get("wpslist", [])))
except Exception as ex:
    print("GL wpslist:", type(ex).__name__, str(ex)[:120])

# 5) Try 193's mgmt on likely fresh-lease addresses (it may have grabbed one now that it's yellow)
print("==== 193 mgmt probe ====")
for host in ["192.168.8.193", "192.168.8.194", "192.168.8.200", "192.168.8.240", "192.168.8.241"]:
    try:
        n = Beacon2(host, "admin", PASS); n.login()
        if n.sid:
            print("   %s login OK, workMode=%s" % (host, n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")))
            break
        else:
            print("   %s mgmt-up but admin login failed (wiped? new pw?)" % host)
    except Exception:
        print("   %s unreachable" % host)

b.close()



"""(1) Fresh state: has 193 progressed on its own? (2) Beryl injection tooling for spoofing
a Nokia root-announce (python3+libpcap?). (3) Capture 195's own 1905 vendor frames as reference.
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def run(l, c, t=40):
    rc, out, err = b.run(c, timeout=t)
    print("==== %s ====" % l)
    print(out.strip()[:1200] or "(empty)")
    print()

run("193 conn_map NOW", "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A8 'ac:8f:a9' | head -12")
run("GL wpslist NOW",
    "true")  # via RPC below

run("i1905d last 15 lines", "tail -15 /var/log/i1905d.log")
run("Beryl injection tooling",
    "which python3 python lua luajit 2>/dev/null; "
    "python3 -c 'import socket; print(\"py3+socket ok\")' 2>/dev/null; "
    "ldconfig -p 2>/dev/null | grep -i pcap | head -2; "
    "python3 -c 'import dpkt' 2>/dev/null && echo dpkt-yes || echo dpkt-no; "
    "python3 -c 'import scapy' 2>/dev/null && echo scapy-yes || echo scapy-no")

# GL RPC wpslist
import json, hashlib
import gl_router as G
PW = os.environ.get("GLPW", "__GLPW__")
try:
    G.login("root", PW)
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt(PW, ch["salt"])
    h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
    r = G.rpc("call", [sid, "mesh", "get_wps_status", {}])
    print("==== GL wpslist ====")
    for e in r.get("result", {}).get("wpslist", []):
        print("   ", e.get("mac"), e.get("node_name"), e.get("status"))
    ms = G.rpc("call", [sid, "mesh", "get_status", {}])
    res = ms.get("result", {})
    print("   wps:", json.dumps(res.get("wps", []))[:200])
except Exception as ex:
    print("GL err:", str(ex)[:100])

# 195 vendor frames: capture 10s, hex, filter 195 src 1905
run("195 1905 frames (10s, hex)",
    "timeout 10 tcpdump -i eth1 -e -s 200 -X 'ether proto 0x893a and ether src MAC_24' 2>/dev/null | head -40")

b.close()
print("DONE")



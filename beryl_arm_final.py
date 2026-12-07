"""FINAL ARM + LEAVE HANGING:
- confirm init.d restart path for gl-mesh/i1905d (service cmd was missing)
- re-assert onboard=1 + new_join_confirmed=1 (the REAL auto-adopt gate)
- restart gl-mesh so the running i1905d re-reads uci
- verify discovery TX on eth1 + ra0 + rax0 + rax3 (eth + both wifi bands)
- snapshot the i1905d RX-watch baseline (this is what we grep when 195 comes up)
Do NOT tear anything down - leave it hunting."""
import os, sys, json, hashlib, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def run(name, cmd, t=40):
    rc, out, err = b.run(cmd, timeout=t)
    print("==== %s ====" % name)
    print(out if out.strip() else "(empty)")
    if err.strip(): print("ERR:", err[:300])
    print()

run("[1] init.d restart scripts present?", "ls -la /etc/init.d/gl-mesh /etc/init.d/i1905d 2>&1; which procd eco 2>/dev/null; echo '--- gl-mesh init head ---'; head -8 /etc/init.d/gl-mesh 2>/dev/null")

run("[2] re-assert auto-adopt flags", "export PATH=/usr/sbin:/usr/bin:/sbin:/bin; uci set gl-mesh.@base[0].onboard=1; uci set gl-mesh.@base[0].new_join_confirmed=1; uci commit gl-mesh; echo 'committed:'; uci get gl-mesh.@base[0].onboard; uci get gl-mesh.@base[0].new_join_confirmed")

# restart gl-mesh via init.d (proper path). i1905d is supervised under gl-mesh/eco.
run("[3] restart gl-mesh (init.d)", "export PATH=/usr/sbin:/usr/bin:/sbin:/bin; /etc/init.d/gl-mesh restart 2>&1; echo 'rc='$?; sleep 6; ps -w | grep -E 'i1905d|gl-mesh' | grep -v grep")
run("[3b] re-assert flag after restart", "export PATH=/usr/sbin:/usr/bin:/sbin:/bin; uci set gl-mesh.@base[0].new_join_confirmed=1; uci commit gl-mesh; uci get gl-mesh.@base[0].new_join_confirmed")

time.sleep(8)
run("[4] discovery TX per iface (last 24)", "grep -E 'TOPOLOGY_DISCOVERY|VENDOR_SPECIFIC' /var/log/i1905d.log | tail -24 | sed -E 's/.*ifname: //' | sort | uniq -c")
# any RX of the beacon families? (this is the flip signal)
run("[5] i1905d RX of beacons (193=ac:8f:a9 / 195=e0:1f:2b) so far",
    "grep -E 'RX' /var/log/i1905d.log | grep -iE 'ac:8f:a9|e0:1f:2b|8f:a9|1f:2b' | tail -8; echo '--- total RX lines:'; grep -c 'RX' /var/log/i1905d.log 2>/dev/null")

# RPC status
try:
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
    h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
    st = G.rpc("call", [sid, "mesh", "get_status", {}]).get("result", {}).get("status", {})
    print("==== [6] mesh.get_status ====")
    print("onbd_scan_status:", st.get("onbd_scan_status"), "| node_add_status:", st.get("node_add_status"),
          "| onbd_code:", json.dumps(st.get("onbd_code")))
    ws = G.rpc("call", [sid, "mesh", "get_wps_status", {}]).get("result", {})
    print("wpslist:", json.dumps(ws.get("wpslist", []))[:400])
except Exception as e:
    print("RPC check err:", str(e)[:150])

b.close()
print("\nLEFT HANGING - Beryl auto-adopts (new_join_confirmed=1) and discovers on eth1+ra0+rax0+rax3.")
print("When 195/193 comes up and is reachable on Beryl, run beryl_watch_adopt.py to capture the i1905d RX + wpslist flip.")


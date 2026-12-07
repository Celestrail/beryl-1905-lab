"""DECISIVE post-WPS read: (1) gl-mesh wps field parsed CORRECTLY (was the PBC received?),
(2) HB710 full footprint NOW: neigh/dhcp/i1905d RX-TX/conn_map - is it even alive & talking
after the cycle, (3) wpslist. Tells us PBC-miss vs PBC-received-but-unaccepted vs HB710-offline."""
import os, sys, re, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
# 1) gl-mesh full status - dump and search for wps/node_add/onboard fields
rc, out, err = b.run("ubus call gl-mesh get_status 2>/dev/null", timeout=25)
raw = out
# find "wps" key with a small json-ish parse
m = re.search(r'"wps"\s*:\s*(\[[^\]]*\]|\{[^}]*\}|"[^"]*"|null)', raw, re.S)
print("==== gl-mesh get_status (raw %d bytes) ====" % len(raw))
if m:
    print("wps field:", m.group(1)[:400])
else:
    print("wps field: NOT IN get_status output - checking other method names...")
    rc, out2, err = b.run("ubus call gl-mesh get_status 2>/dev/null | head -c 400", timeout=20)
    print(raw[:400])
for key in ["node_add_status","onbd_scan_status","onbd_code","initialized","repeater_type"]:
    mk = re.search(r'"%s"\s*:\s*(\[[^\]]*\]|\{[^}]*\}|"[^"]*"|null|\d+)' % key, raw, re.S)
    if mk:
        print("%s = %s" % (key, mk.group(1)[:200]))

# 2) HB710 footprint
rc, out, err = b.run("ip neigh | grep -iE 'e1:5d' || echo 'no e1:5d neigh'", timeout=15)
print("\n==== e1:5d neighbors ====")
print(out.strip())
rc, out, err = b.run("logread -e 0 | grep -i 'e1:5d' | grep -i dhcp | tail -4", timeout=15)
print("==== e1:5d dhcp ====")
print(out.strip() or "(none)")
rc, out, err = b.run("tail -40 /var/log/i1905d.log | grep -a 'e1:5d' | tail -10", timeout=15)
print("==== i1905d recent e1:5d ====")
print(out.strip() or "(no i1905d traffic for e1:5d in last 40 lines)")
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A4 'e1:5d' | head -8", timeout=30)
print("==== conn_map e1:5d ====")
print(out.strip() or "(not in conn_map)")
b.close()

# 3) GL wpslist
try:
    import gl_router as G, hashlib
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    crypt = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    hh = hashlib.sha256(("root:%s:%s"%(crypt,ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username":"root","hash":hh})["result"]["sid"]
    r = G.rpc("call", [sid,"mesh","get_wps_status",{}])
    res = r.get("result", {})
    print("==== GL wpslist ====")
    print(" ", [(e.get("mac"),e.get("status")) for e in res.get("wpslist",[])])
    print("  wps field:", json.dumps(res.get("wps","(none)"))[:200])
except Exception as ex:
    print("GL err:", str(ex)[:80])
print("\nDONE")


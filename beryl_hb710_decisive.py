"""HB710 1905/radio MAC is MAC_05 (the 20: side does the DHCP). Decisive: is HB710
FULLY adopted like 195 (conn_map radios under 'Jim' + two-way i1905d + GL wpslist entry)?"""
import os, sys, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
HB1905 = "MAC_05"; HBDHCP = "MAC_04"
b = BerylSSH()
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null", timeout=30)
lines = out.splitlines()
# find the HB device block (by 22:e1:5d or 20:e1:5d), strict
idx = next((j for j,l in enumerate(lines) if ("e1:5d" in l and "Device[" in l)), None)
if idx is None:
    print("HB710 not yet in conn_map (no Device[] line with e1:5d)")
else:
    nxt = next((j for j in range(idx+1,len(lines)) if re.match(r"\s*Device\[\d\]", lines[j])), None)
    block = lines[idx:nxt if nxt else len(lines)]
    radios = sum(1 for l in block if re.search(r"RADIO\[\d\]", l))
    jims = sum(1 for l in block if "Jim" in l)
    clients = sum(1 for l in block if re.search(r"CLIENT\[\d\]", l))
    print("HB710 Device block (mac in header):")
    print("\n".join(block[:20]))
    print("\nHB710 radios=%d JimVAPs=%d clients=%d" % (radios, jims, clients))
    print(">>> FULLY ADOPTED" if (radios and jims) else ">>> BARE (like 193 was) / not yet synced")
rc, out, err = b.run("grep '22:e1:5d' /var/log/i1905d.log | grep 'RX src' | tail -3", timeout=15)
print("\nHB710 i1905d RX-from (two-way proof):")
print(out.strip() or "(no RX yet - one-way)")
rc, out, err = b.run("logread -e 0 | grep '%s' | grep -i dhcp | tail -3" % HBDHCP, timeout=15)
print("\nHB710 DHCP (20: side):")
print(out.strip() or "(none)")
b.close()
try:
    import gl_router as G, hashlib
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    crypt = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    hh = hashlib.sha256(("root:%s:%s"%(crypt,ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username":"root","hash":hh})["result"]["sid"]
    r = G.rpc("call", [sid,"mesh","get_wps_status",{}])
    print("\nGL wpslist:", [(e.get("mac"),e.get("status")) for e in r.get("result",{}).get("wpslist",[])])
except Exception as ex:
    print("GL err:", str(ex)[:80])
print("DONE")



import os, sys, re, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
rc, out, err = b.run("tail -40 /var/log/i1905d.log | grep -a 'e0:1f:2b' | tail -6", timeout=20)
print("==== 195 in new i1905d ====")
print(out.strip() or "(none)")
rc, out, err = b.run("grep -ac 'AP_AUTOCONFIGURATION' /var/log/i1905d.log; grep -a 'AP_AUTOCONFIGURATION' /var/log/i1905d.log | grep -ac 'e0:1f:2b' || echo 0", timeout=15)
print("autoconfig total / to-195:", out.strip().replace("\n"," "))
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A6 'e0:1f:2b' | head -10", timeout=30)
cm = out.strip()
print("==== 195 conn_map (radios=%d JimVAPs=%d) ====" % (len(re.findall(r'RADIO\[\d\]', cm)), cm.count('Jim')))
print(cm or "(no 195 block)")
rc, out, err = b.run("grep -ac -iE '8f:a9' /var/log/i1905d.log 2>/dev/null || echo 0", timeout=15)
print("193 1905 frames in current log:", out.strip())
def gl_wl():
    try:
        import gl_router as G, hashlib
        G.login("root", os.environ.get("GLPW","__GLPW__"))
        ch = G.rpc("challenge", {"username":"root"})["result"]
        crypt = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
        hh = hashlib.sha256(("root:%s:%s"%(crypt,ch["nonce"])).encode()).hexdigest()
        sid = G.rpc("login", {"username":"root","hash":hh})["result"]["sid"]
        r = G.rpc("call", [sid,"mesh","get_wps_status",{}])
        return [(e.get("mac"),e.get("status")) for e in r.get("result",{}).get("wpslist",[])]
    except Exception as ex:
        return ["ERR:"+str(ex)[:60]]
print("GL wpslist:", gl_wl())
b.close()
print("DONE")


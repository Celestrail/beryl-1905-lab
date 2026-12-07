"""CRISP 25s check: has Beryl started AP_AUTOCONFIG on HB710 yet, do radios appear, and does
the GL layer now know HB710 as a join candidate? (Replaces the long monitors.)"""
import os, sys, re, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
time.sleep(3)
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A6 'e1:5d' | head -12", timeout=30)
cm = out.strip()
radios = len(re.findall(r"RADIO\[\d\]", cm)); jims = cm.count("Jim")
print("==== HB710 conn_map now ====")
print(cm or "(no e1:5d block yet)")
print("radios=%d JimVAPs=%d" % (radios, jims))

# has AP_AUTOCONFIG been issued to HB710's 1905 MACs?
rc, out2, err = b.run("grep -aE '22:e1:5d' /var/log/i1905d.log | grep -aE 'AP_AUTOCONFIG|0x0008|0x0007' | tail -6", timeout=20)
print("\n==== Beryl AP_AUTOCONFIG to HB710 ====")
print(out2.strip() or "(none yet - controller hasn't started radio-sync for HB710)")

# GL onboarding / candidate view
rc, out3, err = b.run("ubus call gl-mesh get_status 2>/dev/null | grep -aiE 'onboard|candidate|join|e1:5d' | head -12", timeout=25)
print("\n==== gl-mesh onboarding/candidate (HB710) ====")
print(out3.strip() or "(HB710 not surfaced as a GL onboarding candidate)")
b.close()

# GL wpslist
try:
    import gl_router as G, hashlib
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    crypt = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    hh = hashlib.sha256(("root:%s:%s"%(crypt,ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username":"root","hash":hh})["result"]["sid"]
    r = G.rpc("call", [sid,"mesh","get_wps_status",{}])
    wl = [(e.get("mac"),e.get("status")) for e in r.get("result",{}).get("wpslist",[])]
    print("\nGL wpslist:", wl, "| HB710 in list:", any("e1:5d" in m.lower() for m,_ in wl))
except Exception as ex:
    print("GL err:", str(ex)[:70])
print("DONE")


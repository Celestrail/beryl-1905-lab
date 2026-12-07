"""Beryl's serial ("the Beryl code") + confirm the 1905 root MAC to type into 193's
onboarding form. Try the GL.iNet system-info RPCs that carry the serial."""
import os, sys
sys.path.insert(0, os.getcwd())
import gl_router as G, hashlib, json
P = os.environ.get("GLPW","__GLPW__")
G.login("root", P)
ch = G.rpc("challenge", {"username":"root"})["result"]
crypt = G.sha256_crypt(P, ch["salt"])
hh = hashlib.sha256(("root:%s:%s"%(crypt,ch["nonce"])).encode()).hexdigest()
sid = G.rpc("login", {"username":"root","hash":hh})["result"]["sid"]

# try the RPCs that usually carry the device serial
for method, obj in [
    ("get_system_information","system"),
    ("get_system_info","system"),
    ("get_info","system"),
    ("get_serial","system"),
    ("get_system_information","info"),
]:
    try:
        r = G.rpc("call",[sid,obj,method,{}])
        res = r.get("result",{})
        s = json.dumps(res)
        if "serial" in s.lower() or "SN" in s or "Serial" in s:
            print("%s.%s -> %s" % (obj,method, s[:400]))
    except Exception as ex:
        print("%s.%s -> (no: %s)" % (obj,method,str(ex)[:50]))

# Also dump login result (sometimes carries board serial) + board file via ssh
b = None
try:
    from beryl_ssh import BerylSSH
    b = BerylSSH()
    for cmd in ["cat /etc/information 2>/dev/null",
                "ubus call gl_system get_system_information 2>/dev/null | head -c 500",
                "ubus list 2>/dev/null | grep -iE 'serial|info|board' | head"]:
        rc,out,err = b.run(cmd, timeout=20)
        print(">> %s\n   %s" % (cmd, out.strip()[:300] or "(empty)"))
except Exception as ex:
    print("ssh err", str(ex)[:80])
if b: b.close()
print("MAC to type: MAC_09")
print("DONE")



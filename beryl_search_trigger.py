import os, sys, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

# (A) did Beryl TX anything TO the beacon MACs (unicast response to our SEARCH)?
b = BerylSSH()
def bsh(cmd, t=40):
    rc,out,err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [A] Beryl i1905d TX to beacon MACs (ac:8f:a9 / e0:1f:2b) - unicast responses? ==")
print(bsh("grep -ah 'TX src' /var/log/i1905d.log /tmp/log/i1905d.log.0* 2>/dev/null "
          "| grep -E 'dst: (ac:8f:a9|e0:1f:2b)' | tail -12"))

# (B) is Beryl's i1905d even in 'searching' onbd state? What triggers it?
print("\n== [B] onbd_scan_status transition check + trigger ==")
G.login("root", os.environ.get("GLPW","__GLPW__"))
ch = G.rpc("challenge", {"username":"root"})["result"]
cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
    ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
def call(m,p=None):
    r = G.rpc("call",[sid,"mesh",m] + ([p] if p is not None else []))
    return r.get("result", r.get("error"))

# mesh.set_onboard_code - try various shapes to force a scan
for shape in [None, {}, {"onboard":1}, {"search":1}, {"start":1}, {"scan":1}, {"enabled":1}]:
    r = call("set_onboard_code", shape)
    print("set_onboard_code %s -> %s" % (shape, json.dumps(r)[:120] if r is not None else "null"))

# try gl-mesh ubus methods that might exist
bsh("ubus call gl-mesh get_onbd_status '{}' 2>&1; ubus call gl-mesh onbd_search '{}' 2>&1; "
    "ubus call gl-mesh start_onboarding '{}' 2>&1; ubus call gl-mesh do_onboard '{}' 2>&1")

# (C) Beryl's i1905d log: look for the SEARCH RX + any response/tx to that MAC in the SAME second
print("\n== [C] i1905d log around the most recent SEARCH RX ==")
print(bsh("grep -an 'AP_AUTOCONFIGURATION_SEARCH' /var/log/i1905d.log /tmp/log/i1905d.log.0* 2>/dev/null | tail -3; "
          "echo '---'; tail -20 /var/log/i1905d.log | grep -vE 'TOPOLOGY_DISCOVERY|VENDOR_SPECIFIC' ; "
          "echo '--- all non-topo/vendor RX+TX:'; "
          "grep -avE 'TOPOLOGY_DISCOVERY|VENDOR_SPECIFIC' /var/log/i1905d.log | tail -15"))

# (D) check gl-mesh logs for onboarding events
print("\n== [D] gl-mesh log onboarding events ==")
print(bsh("grep -iaE 'onboard|onb_|join|search|AP_AUTO' /var/log/gl-mesh 2>/dev/null | tail -15; "
          "echo '--- wld ---'; grep -iaE 'onboard|onb_|join|search' /var/log/gl-mesh-wld 2>/dev/null | tail -10"))

b.close()
print("DONE")


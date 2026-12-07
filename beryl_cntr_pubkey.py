"""Root-cause the cntr_add_node error:
 [1] FULL traceback text from gl-mesh log (the 21:44:28 error)
 [2] where the controller pubkey lives / gets generated (strings + onbd_code refresh RPC)
 [3] re-check /proc mesh_node (was empty after acl restart) + re-trigger with frames,
     tail the exact log lines as cntr_add_node runs"""
import os, sys, json, hashlib, time, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def bsh(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] full cntr_add_node error text ==")
print(bsh("grep -a -B3 -A8 'cntr_add_node\\|onbd_controller.lua:33' /var/log/gl-mesh /tmp/log/gl-mesh.0* 2>/dev/null | tail -50", t=40))

print("== [2] pubkey source: strings + onbd_code refresh ==")
print(bsh("echo '--- onbd_controller: pubkey-related strings ---'; "
          "strings /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua | grep -aiE 'pubkey|privkey|x25519|ecdH|onbd_code|keypair|store|/etc/amx|device-info' | sort -u | head -30; "
          "echo '--- crypt module funcs ---'; "
          "strings /usr/local/lib/lua/5.4/gl/mesh/crypt.so 2>/dev/null | grep -aiE 'x25519|ecdh|key' | sort -u | head -12; "
          "echo '--- /etc/amx/device-info (where GL stores device keys?) ---'; "
          "ls -la /etc/amx/device-info/ 2>/dev/null; cat /etc/amx/device-info/device-info.odl 2>/dev/null | head -25", t=50))

def rpc_call(m, p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))

for meth in ("refresh_onbd_code", "update_onbd_code", "set_onboard_code"):
    try:
        print("  %s -> %s" % (meth, json.dumps(rpc_call(meth, {}))[:120]))
    except Exception as e:
        print("  %s ERR %s" % (meth, str(e)[:60]))

print("== [3] re-verify /proc mesh_node + re-trigger with frames ==")
print("mesh_node:", bsh("cat /proc/gl-black_white_list/mesh_node 2>/dev/null").strip() or "(empty now)")
f193 = bsh("cat /tmp/_fz_193_se.hex 2>/dev/null").strip()
f195 = bsh("cat /tmp/_fz_195_se.hex 2>/dev/null").strip()
print("frames:", bool(f193), bool(f195))
if f193 and f195:
    from scapy.all import conf, Ether, Raw, sendp
    IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
    F193 = Ether(dst="MAC_03", src="MAC_17", type=0x893a) / Raw(load=bytes.fromhex(f193))
    F195 = Ether(dst="MAC_03", src="MAC_24", type=0x893a) / Raw(load=bytes.fromhex(f195))
    stop = {"run": True}
    def pump():
        end = time.time() + 40
        while stop["run"] and time.time() < end:
            sendp(F193, iface=IF, loop=0, verbose=False)
            sendp(F195, iface=IF, loop=0, verbose=False)
            time.sleep(2.5)
    p = threading.Thread(target=pump, daemon=True); p.start()
    time.sleep(4)
    print("trigger ->", json.dumps(rpc_call("trigger_onbd_scan", {}))[:80])
    time.sleep(45); stop["run"] = False; p.join(timeout=5)
    print("--- gl-mesh log tail (cntr_add_node / adding agent / errors) ---")
    print(bsh("tail -n 60 /var/log/gl-mesh 2>/dev/null | grep -avE 'query firmware|dm:object|WLD-SYNC|AMX' | tail -30", t=40))
ws = rpc_call("get_wps_status", {})
print("wpslist:", json.dumps(ws.get("wpslist", []) if isinstance(ws, dict) else ws)[:300])
b.close()
print("DONE")



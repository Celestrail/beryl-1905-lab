"""Cut the gate via GL's own UCI node registry (the real whitelist writer):
 [1] snapshot gl-mesh uci; add gl-mesh node sections (factory_mac per beacon); commit
 [2] restart gl-mesh; re-assert new_join_confirmed; verify /proc mesh_node gained the beacons
 [3] re-fire agent-scan VENDOR frames (rebuild on Beryl if the hex files are gone)
 [4] trigger_onbd_scan + add_nodes{maclist} (GL's app-side 'add node' path) + poll
 [5] verdict from gl-mesh log (adding agent / blocked / invalid / add nodes success)
Reversible: restore from the uci snapshot at the end if the scan fails clean."""
import os, sys, json, hashlib, time, threading, subprocess
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

MAC193 = "MAC_17"   # 193 root/factory MAC
MAC195 = "MAC_24"   # 195 root/factory MAC

b = BerylSSH()
def bsh(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

def rpc_call(m, p=None, timeout=25):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))

print("== [1] snapshot + add UCI gl-mesh node sections ==")
out = bsh("cp /etc/config/gl-mesh /etc/config/gl-mesh.bak.nodeadd && echo snapshot-ok; "
          "n1=$(uci add gl-mesh node); n2=$(uci add gl-mesh node); "
          "uci set gl-mesh.$n1.name='193'; uci set gl-mesh.$n1.manufacturer='Nokia'; "
          "uci set gl-mesh.$n1.model='Beacon 2'; uci set gl-mesh.$n1.factory_mac='%s'; "
          "uci set gl-mesh.$n2.name='195'; uci set gl-mesh.$n2.manufacturer='Nokia'; "
          "uci set gl-mesh.$n2.model='Beacon 2'; uci set gl-mesh.$n2.factory_mac='%s'; "
          "uci commit gl-mesh; echo commit_rc=$?; echo '--- uci now ---'; uci show gl-mesh" % (MAC193, MAC195), t=30)
print(out)

print("== [2] restart gl-mesh + re-assert flags + verify mesh_node proc ==")
out = bsh("/etc/init.d/gl-mesh restart 2>&1; echo restart_rc=$?; sleep 5; "
          "echo \"new_join_confirmed=$(uci get gl-mesh.@base[0].new_join_confirmed)\"; "
          "echo \"onboard=$(uci get gl-mesh.@base[0].onboard)\"; "
          "echo '--- mesh_node now ---'; cat /proc/gl-black_white_list/mesh_node; "
          "echo '--- gl-mesh procs ---'; ps -w | grep -a '[g]l-mesh' | head -3", t=50)
print(out)

print("== [3] ensure agent-scan frames exist on Beryl, else rebuild ==")
have = bsh("wc -c /tmp/_fz_193_se.hex /tmp/_fz_195_se.hex 2>/dev/null").strip()
print("existing frame hexes:", have if have else "(missing - rebuilding)")
if "0" in have or not have:
    # rebuild via the proven builder script on the PC side (writes /tmp/_fz_* on Beryl)
    r = subprocess.run([r"C:\Users\__USER__\AppData\Local\Programs\Python\Python312\python.exe",
                        os.path.join(os.getcwd(), "beryl_adopt2.py")],
                       capture_output=True, text=True, timeout=240)
    print(r.stdout[-1500:])
    if r.returncode != 0:
        print("rebuild rc=%s err: %s" % (r.returncode, (r.stderr or "")[-300:]))

print("== [4] fire frames + trigger scan + add_nodes ==")
f193 = bsh("cat /tmp/_fz_193_se.hex 2>/dev/null").strip()
f195 = bsh("cat /tmp/_fz_195_se.hex 2>/dev/null").strip()
print("frames:", bool(f193), bool(f195))
if f193 and f195:
    from scapy.all import conf, Ether, Raw, sendp
    IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
    F193 = Ether(dst="MAC_03", src=MAC193, type=0x893a) / Raw(load=bytes.fromhex(f193))
    F195 = Ether(dst="MAC_03", src=MAC195, type=0x893a) / Raw(load=bytes.fromhex(f195))
    stop = {"run": True}; sent = {}
    def pump(secs):
        end = time.time()+secs
        while stop["run"] and time.time() < end:
            for nm, fr in (("193",F193),("195",F195)):
                try: sendp(fr, iface=IF, loop=0, verbose=False); sent[nm]=sent.get(nm,0)+1
                except Exception: pass
            time.sleep(2.5)
    p = threading.Thread(target=pump, args=(70,), daemon=True); p.start()
    time.sleep(6)
    print("trigger_onbd_scan ->", json.dumps(rpc_call("trigger_onbd_scan", {}))[:80])
    # add_nodes on its own thread: it BLOCKS until nodes online/timeout - don't stall the poll
    ad = {"res": None}
    def run_add_nodes():
        try: ad["res"] = rpc_call("add_nodes", {"maclist":[MAC193, MAC195]}, timeout=90)
        except Exception as e: ad["res"] = {"_exc": str(e)[:80]}
    t2 = threading.Thread(target=run_add_nodes, daemon=True); t2.start()
    time.sleep(30)
    last = None
    while p.is_alive():
        time.sleep(10)
        st = rpc_call("get_status", {}); st = st.get("status", st) if isinstance(st, dict) else {}
        ws = rpc_call("get_wps_status", {})
        wl = ws.get("wpslist", []) if isinstance(ws, dict) else []
        line = "onbd=%s node_add=%s wps=%s" % (st.get("onbd_scan_status"), st.get("node_add_status"),
              sorted({(e.get("mac") if isinstance(e,dict) else e) for e in wl}))
        if line != last: print("%s %s (add_nodes: %s)" % (time.strftime("%H:%M:%S"), line, "pending" if t2.is_alive() else json.dumps(ad["res"])[:80])); last = line
    stop["run"] = False; p.join(timeout=5)
    print("sent:", sent, "| add_nodes:", json.dumps(ad["res"])[:120])
else:
    print("(frames missing - trigger + add_nodes only)")
    print("trigger_onbd_scan ->", json.dumps(rpc_call("trigger_onbd_scan", {}))[:80])
    ad = {}
    try: ad["res"] = rpc_call("add_nodes", {"maclist":[MAC193, MAC195]}, timeout=90)
    except Exception as e: ad["res"] = {"_exc": str(e)[:80]}
    print("add_nodes:", json.dumps(ad.get("res"))[:120])

print("== [5] VERDICT ==")
out = bsh("echo '--- scan finished lines ---'; grep -ah 'onboarding scan finished' /var/log/gl-mesh /tmp/log/gl-mesh.0* 2>/dev/null | tail -3; "
          "echo '--- agent lines ---'; grep -ahE 'adding agent|add nodes|PRECONFIG-CANDIDATE|blocked|invalid format|direct_candidat|scan_accept' /var/log/gl-mesh /tmp/log/gl-mesh.0* 2>/dev/null | tail -12; "
          "echo '--- last i1905d RX of beacons ---'; grep -ah 'RX src' /var/log/i1905d.log 2>/dev/null | grep -aE '%s|%s' | tail -4" % (MAC193, MAC195), t=40)
print(out if out.strip() else "(empty)")
ws = rpc_call("get_wps_status", {})
print("wpslist:", json.dumps(ws.get("wpslist", []) if isinstance(ws, dict) else ws)[:500])
st = rpc_call("get_status", {}); st = st.get("status", st) if isinstance(st, dict) else {}
print("node_add:", st.get("node_add_status"), "| onbd_scan:", st.get("onbd_scan_status"))

# leave the node sections in place (that's the point); note the restore command
print("\nrestore-if-needed: cp /etc/config/gl-mesh.bak.nodeadd /etc/config/gl-mesh && uci commit gl-mesh && /etc/init.d/gl-mesh restart")
b.close()
print("DONE")




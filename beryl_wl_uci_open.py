"""Route B (rooted, device-side): open the GL direct-candidate gate via its OWN config layer.
 1) full gl-black_white_list UCI + how /proc mesh_node is fed (netify module, init script).
 2) add 193/195 factory MACs to the MESH white list (uci add + commit + reload module).
 3) verify /proc/gl-black_white_list/mesh_node gained both MACs.
 4) re-fire byte-exact agent-scan SEARCH frames (Beryl-built /tmp/_fz_*_se.hex) + trigger_onbd_scan
    + capture gl-mesh 'adding agent' / 'add nodes success' + wpslist flip."""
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
    return out

print("== [1] full gl-black_white_list UCI + module ==")
print(bsh("uci show gl-black_white_list; echo '--- module/init refs ---'; "
          "grep -rl 'mesh_node\\|gl-black_white_list' /etc/init.d /etc/netifyd /etc/hotplug.d /usr/sbin 2>/dev/null | head; "
          "echo '--- control verbs accepted ---'; cat /proc/gl-black_white_list/control 2>/dev/null"))

print("== [2] add beacons to MESH white list ==")
out = bsh("# first clear any blacklist pollution, then add to the mesh-node white set\n"
          "uci -q del gl-black_white_list.black 2>/dev/null; uci -q del gl-black_white_list.white 2>/dev/null; "
          "uci -q set gl-black_white_list.white=list; uci -q set gl-black_white_list.black=list; "
          "for m in MAC_17 MAC_24; do "
          "  i=$(uci -q add gl-black_white_list white 2>/dev/null); echo \"white idx=$i\"; "
          "  uci -q set gl-black_white_list.@white[$i].mac=$m 2>/dev/null; "
          "  uci -q set gl-black_white_list.@white[$i].mac_addr=$m 2>/dev/null; done; "
          "uci commit gl-black_white_list 2>&1; echo commit_rc=$?; "
          "/etc/init.d/gl-black_white_list reload 2>&1 || service gl-black_white_list restart 2>&1; sleep 2; "
          "echo '--- mesh_node now ---'; cat /proc/gl-black_white_list/mesh_node")
print(out)

print("== [2b] if the above didn't land, show how entries are actually keyed ==")
print(bsh("uci show gl-black_white_list | grep -aiE 'mac|list|white' | head -20"))

# fire SEARCH + trigger scan + capture
print("== [3] re-fire agent-scan SEARCH (Beryl-built frames) + trigger scan ==")
f193 = bsh("cat /tmp/_fz_193_se.hex 2>/dev/null").strip()
f195 = bsh("cat /tmp/_fz_195_se.hex 2>/dev/null").strip()
# fall back to _fr_ files if _fz missing
if not f193: f193 = bsh("cat /tmp/_fr_193.hex 2>/dev/null").strip()
if not f195: f195 = bsh("cat /tmp/_fr_195.hex 2>/dev/null").strip()
print("fr193 bytes:", len(f193)//2, "fr195 bytes:", len(f195)//2)
if not f193 or not f195:
    print("no frames - abort wire step"); b.close(); sys.exit(0)

from scapy.all import conf, Ether, Raw, sendp
IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
F193 = Ether(dst="MAC_03", src="MAC_17", type=0x893a) / Raw(load=bytes.fromhex(f193))
F195 = Ether(dst="MAC_03", src="MAC_24", type=0x893a) / Raw(load=bytes.fromhex(f195))

def rpc_call(m, p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))

stop = {"run": True}
sent = {}
def pump(secs):
    end = time.time()+secs
    while stop["run"] and time.time() < end:
        for nm, fr in (("193",F193),("195",F195)):
            try: sendp(fr, iface=IF, loop=0, verbose=False); sent[nm]=sent.get(nm,0)+1
            except Exception: pass
        time.sleep(2.5)

p = threading.Thread(target=pump, args=(40,), daemon=True); p.start()
time.sleep(5)
print("trigger_onbd_scan ->", json.dumps(rpc_call("trigger_onbd_scan", {}))[:100])
last=None
while p.is_alive():
    time.sleep(8)
    st = rpc_call("get_status", {})
    st = st.get("status", st) if isinstance(st, dict) else {}
    ws = rpc_call("get_wps_status", {})
    wl = ws.get("wpslist", []) if isinstance(ws, dict) else []
    line = "onbd=%s node_add=%s wps=%s" % (st.get("onbd_scan_status"), st.get("node_add_status"),
          sorted({(e.get("mac") if isinstance(e,dict) else e) for e in wl}))
    if line != last:
        print("%s %s" % (time.strftime("%H:%M:%S"), line)); last = line
stop["run"]=False
p.join(timeout=5)
print("sent:", sent, "| final poll:", last if last else "(none)")

print("== [4] verdict: did the gate open? ==")
out = bsh("echo '--- gl-mesh: adding agent / add nodes / preconfig lines (newest) ---'; "
          "grep -ahE 'adding agent|add nodes success|PRECONFIG-CANDIDATE|agent scan vie|candidat|direct_candidate' /var/log/gl-mesh /tmp/log/gl-mesh.0* 2>/dev/null | tail -12; "
          "echo '--- scan verdict ---'; grep -ah 'onboarding scan finished' /var/log/gl-mesh /tmp/log/gl-mesh.0* 2>/dev/null | tail -3; "
          "echo '--- i1905d RX SEARCH (new) ---'; grep -ah 'AP_AUTOCONFIGURATION_SEARCH' /var/log/i1905d.log /tmp/log/i1905d.log.0* 2>/dev/null | tail -4; "
          "echo '--- mesh_node proc now ---'; cat /proc/gl-black_white_list/mesh_node")
print(out if out.strip() else "(empty)")
try:
    ws = rpc_call("get_wps_status", {})
    print("wpslist:", json.dumps(ws.get("wpslist", []) if isinstance(ws,dict) else ws)[:600])
except Exception as e:
    print("verdict rpc err", str(e)[:80])
b.close()
print("DONE")



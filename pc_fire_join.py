"""Fire Beryl-built agent-scan SEARCH frames from the PC onto Beryl br-lan (Ethernet4),
trigger onbd scan, and capture the full adopt back-and-forth.
Frames: L2(dst=MAC_03, src=<beacon MAC>, etype=0x893a) + Beryl's i1905 body from /tmp/_fr_*.hex"""
import os, sys, time, json, hashlib, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from scapy.all import conf, Ether, Raw, sendp
import gl_router as G
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=40):
    rc, out, _ = b.run(cmd, timeout=t)
    return out

f193 = bsh("cat /tmp/_fr_193.hex").strip()
f195 = bsh("cat /tmp/_fr_195.hex").strip()
print("fr193 bytes:", len(f193)//2, "| fr195 bytes:", len(f195)//2)

IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
print("iface:", IF)

def frame(i1905hex, srcmac):
    body = bytes.fromhex(i1905hex)
    return Ether(dst="MAC_03", src=srcmac, type=0x893a) / Raw(load=body)

F193 = frame(f193, "MAC_17")
F195 = frame(f195, "MAC_24")
print("193 L2 frame len:", len(F193), "| 195 L2 frame len:", len(F195))

def rpc_call(m, p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    r = G.rpc("call",[sid,"mesh",m] + ([p] if p is not None else []))
    return r.get("result", r.get("error"))

def status():
    try:
        st = rpc_call("get_status", {})
        st = st.get("status", st) if isinstance(st, dict) else {}
        ws = rpc_call("get_wps_status", {})
        wl = ws.get("wpslist", []) if isinstance(ws, dict) else []
        return st, wl
    except Exception as e:
        return {"err":str(e)[:50]}, []

stop = {"run": True}
sent = {"193":0, "195":0}
def pump(secs):
    end = time.time() + secs
    while stop["run"] and time.time() < end:
        for tag, fr in (("193", F193), ("195", F195)):
            try:
                sendp(fr, iface=IF, loop=0, verbose=False)
                sent[tag] += 1
            except Exception as e:
                print("send err", str(e)[:40])
        time.sleep(3)

def watcher(secs):
    end = time.time() + secs
    last = None
    while stop["run"] and time.time() < end:
        time.sleep(10)
        st, wl = status()
        macs = sorted({(e.get("mac") if isinstance(e, dict) else e) for e in wl})
        line = "node_add=%s onbd_scan=%s wps=%s" % (st.get("node_add_status"), st.get("onbd_scan_status"), macs)
        if line != last:
            print("%s BERYL %s" % (time.strftime("%H:%M:%S"), line))
            last = line

print("== fire frames (60s) ==")
p = threading.Thread(target=pump, args=(60,), daemon=True)
p.start()
time.sleep(5)
print("== trigger_onbd_scan ==")
print(" ->", json.dumps(rpc_call("trigger_onbd_scan", {}))[:150])
w = threading.Thread(target=watcher, args=(60,), daemon=True)
w.start()
time.sleep(58)
stop["run"] = False
p.join(timeout=5); w.join(timeout=5)

print("\n== FINAL status ==")
st, wl = status()
print("node_add:", st.get("node_add_status"), "| onbd_scan:", st.get("onbd_scan_status"))
print("wpslist:", json.dumps(wl)[:500])

print("\n== gl-mesh onboarding log ==")
print(bsh("grep -aE 'onboarding scan|adding agent|add nodes|agent scan|vie|parse' /var/log/gl-mesh /var/log/gl-mesh-wld 2>/dev/null | tail -20"))
print("== i1905d RX of the beacons (SEARCH) ==")
print(bsh("grep -ah 'AP_AUTOCONFIGURATION_SEARCH' /var/log/i1905d.log /tmp/log/i1905d.log.0* 2>/dev/null | tail -6; echo '--- responses (0x0008/9) ---'; grep -ah 'type: 0x000[89]' /var/log/i1905d.log /tmp/log/i1905d.log.0* 2>/dev/null | tail -8"))
b.close()
print("sent:", sent, "DONE")



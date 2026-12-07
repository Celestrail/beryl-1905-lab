"""Close out option 1: what gates the controller X25519 pubkey, and is it flip-able?
 [1] native gl-mesh context around 'cntr has no pubkey' / pubkey-gen gating (strings with offset)
 [2] does forcing new_join_confirmed / a UCI flip / cntr_broadcast_pubkey produce a pubkey on wire?
 [3] confirm lfactory write lock is root-immune (write_gl_encrypted_macs reason)
 [4] if pubkey IS flip-able: flip it, re-scan, re-fire SEARCH, and check cntr_add_node no longer crashes.
"""
import os, sys, json, hashlib, time, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G
from scapy.all import conf, Ether, sniff

b = BerylSSH()
def bsh(cmd, t=90):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] native gating context ==")
print(bsh("echo '--- gl-mesh: pubkey/join/cloud/fuse context ---'; "
          "strings /usr/sbin/gl-mesh | grep -aniE 'pubkey|privkey|x25519|new_join|join_confirmed|fuse|efuse|otp|cloud|pairing|onboard' | head -25; "
          "echo '--- i1905c.so same ---'; strings /usr/local/lib/lua/5.4/gl/mesh/i1905c.so 2>/dev/null | grep -aniE 'pubkey|join_confirmed|cloud|fuse|otp|write_gl|read_gl' | head -25; "
          "echo '--- lfactory lock reason ---'; strings /usr/local/lib/lua/5.4/lfactory.so 2>/dev/null | grep -aniE 'locked|write|protect|encrypt|otp|fuse|/dev|/sys|partition|allow' | head -20", t=60))

print("== [2] try to FLIP the controller pubkey ==")
# Current state
print("new_join_confirmed now:", bsh("uci get gl-mesh.@base[0].new_join_confirmed 2>/dev/null").strip() or "(unset)")
# Try the known flip-able knobs
bsh("uci set gl-mesh.@base[0].new_join_confirmed=1; uci commit gl-mesh; /etc/init.d/gl-mesh restart 2>/dev/null; sleep 4", t=40)
print("after flip+restart new_join_confirmed:", bsh("uci get gl-mesh.@base[0].new_join_confirmed 2>/dev/null").strip())
# is there an RPC to broadcast / gen?
def rpc_call(m, p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))
for m in ("broadcast_cntr_pubkey","cntr_broadcast_pubkey","gen_cntr_pubkey","set_pubkey","enable_onboarding"):
    print("  %-22s -> %s" % (m, json.dumps(rpc_call(m, {}))[:110]))
# sniff for pubkey
BERYL_MACS={"MAC_09","MAC_08"}
cap=[]
def cb(pkt):
    if pkt.haslayer(Ether) and pkt[Ether].type==0x893a and pkt[Ether].src in BERYL_MACS: cap.append(bytes(pkt))
IF=next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
print("trigger ->", json.dumps(rpc_call("trigger_onbd_scan",{}))[:60])
sniff(iface=IF, timeout=30, filter="ether proto 0x893a", prn=cb, store=0)
import struct
found=False
for raw in cap:
    i=raw.find(bytes.fromhex("9483c4"))
    if i<0: continue
    gl_ie=raw[i+3:]
    i4=struct.unpack('>I',gl_ie[:4])[0] if len(gl_ie)>=4 else None
    if i4==1: found=True; print("  CNTR_PUBKEY frame I4=1 gl_ie=%s"%gl_ie[:48].hex())
print("controller pubkey on wire after flip:", found)
# check the log line now
print("cntr-has-no-pubkey lines in fresh gl-mesh:", bsh("grep -ac 'cntr has no pubkey' /var/log/gl-mesh 2>/dev/null").strip() or "0")

print("== [3] lfactory root-immune confirm ==")
print(bsh("/usr/bin/eco -e \"local lf=require 'lfactory'; print('root get=',tostring(lf.get_encrypted_macs()),'root set=',tostring(lf.set_encrypted_macs({'MAC_17'})))\" 2>&1", t=30))

print("== [4] verdict: can cntr_add_node be satisfied? ==")
# info=nil means the pending-candidate record (with shared_key) is absent.
# It is only populated when a REAL agent completes association (add_agent_to_pending_scan).
# Confirm onbd_scan_agents is empty / no pending candidates:
print("onbd scan agents state:", json.dumps(rpc_call("get_onbd_code",{}))[:120])
print("wpslist:", json.dumps(rpc_call("get_wps_status",{}))[:200])
b.close()
print("DONE")



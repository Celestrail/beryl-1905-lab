"""Settle option-1's open question: is there a WRITABLE surface that gives the controller a keypair?
 1. read public-vendor.lua + public.lua (tiny -> likely plain source) : exact public method names
 2. enumerate gl-mesh native + controller.lua const-pool for ANY keypair/pairing/session/gen methods I missed
 3. confirm lfactory store is truly locked + identify its backing (OTP/partition) via strings
 4. re-sniff: during a FRESH onbd_code window, does OUI_TYPE_CNTR_PUBKEY (32B) ever appear in Beryl VIEs?
 => tells us whether the controller CAN produce a pubkey at all (option-1 feasible) or the store is truly dead."""
import os, sys, json, hashlib, time, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G
from scapy.all import conf, Ether

b = BerylSSH()
def bsh(cmd, t=90):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] public API (source) ==")
print(bsh("echo '--- public-vendor.lua ---'; cat /usr/local/lib/lua/5.4/gl/mesh/public-vendor.lua 2>/dev/null; "
          "echo '--- public.lua (first 40 lines) ---'; head -40 /usr/local/lib/lua/5.4/gl/mesh/public.lua 2>/dev/null; "
          "echo '--- public.lua method-ish strings ---'; strings /usr/local/lib/lua/5.4/gl/mesh/public.lua | grep -aiE '^[a-z_]+$' | sort -u | head -40", t=50))

print("== [2] keypair/pairing/session method hunt (native + controller + onbd) ==")
print(bsh("for s in /usr/sbin/gl-mesh /usr/local/lib/lua/5.4/gl/mesh/controller.lua /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua /usr/local/lib/lua/5.4/gl/mesh/crypt.so; do "
          "echo \"--- $(basename $s) ---\"; strings \"$s\" 2>/dev/null | grep -aiE 'keypair|pairing|pair_|gen_key|key_gen|cntr_key|set_pubkey|inject|session|refresh_onbd|onbd_code|code_remain|activate' | sort -u | head -20; done", t=60))

print("== [3] lfactory backing + lock ==")
print(bsh("echo '--- lfactory.so strings (backing/lock) ---'; strings /usr/local/lib/lua/5.4/lfactory.so 2>/dev/null | grep -aiE 'otp|efuse|rpmb|/dev/|/sys/|factory|lock|protect|encrypt|/data|/etc|partition|write' | sort -u | head -25; "
          "echo '--- live test get/set ---'; /usr/bin/eco -e \"local lf=require 'lfactory'; print('get=',tostring(lf.get_encrypted_macs())); print('set=',tostring(lf.set_encrypted_macs({'MAC_17'})))\" 2>&1; "
          "echo '--- any backing file referenced ---'; ls -la /dev/otp* /dev/efuse* /sys/class/otp* 2>/dev/null; mount | grep -aiE 'otp|factory|rpmb' ", t=50))

print("== [4] re-sniff controller pubkey during a fresh onbd window ==")
def rpc_call(m, p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))
print("fresh onbd_code ->", json.dumps(rpc_call("get_onbd_code", {})))
# restart onboarding to force cntr_broadcast_pubkey, then sniff
bsh("/etc/init.d/gl-mesh restart 2>/dev/null; sleep 3", t=30)
bsh("uci get gl-mesh.@base[0].new_join_confirmed 2>/dev/null || echo 0; uci set gl-mesh.@base[0].new_join_confirmed=1; uci commit gl-mesh; /etc/init.d/gl-mesh restart 2>/dev/null; sleep 2", t=40)
from scapy.all import sniff
BERYL_MACS = {"MAC_09","MAC_08"}
cap=[]
def cb(pkt):
    if pkt.haslayer(Ether) and pkt[Ether].type==0x893a and pkt[Ether].src in BERYL_MACS:
        cap.append(bytes(pkt))
IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
print("trigger ->", json.dumps(rpc_call("trigger_onbd_scan", {}))[:80])
sniff(iface=IF, timeout=35, filter="ether proto 0x893a", prn=cb, store=0)
print("captured %d Beryl i1905 frames; scanning for OUI_TYPE_CNTR_PUBKEY (I4=1) + 32B pubkey..." % len(cap))
import struct
found=False
for raw in cap:
    idx = raw.find(bytes.fromhex("9483c4"))
    if idx<0: continue
    gl_ie = raw[idx+3:]
    i4 = struct.unpack('>I', gl_ie[:4])[0] if len(gl_ie)>=4 else None
    # a CNTR_PUBKEY msg (I4==1) should carry a 32B pubkey in the dd-data
    blob = gl_ie[4:]
    if i4==1 and any(len(x)>=32 for x in [blob]):
        found=True
        print("  CNTR_PUBKEY frame! I4=%d len=%d hex=%s" % (i4, len(gl_ie), gl_ie[:64].hex()))
    else:
        pass
print("controller pubkey on wire:", found)
b.close()
print("DONE")



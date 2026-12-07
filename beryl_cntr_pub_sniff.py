"""Decisive option-1 test: does the controller HAVE a keypair (cntr pubkey) to ECDH with?
 1. fetch onbd.lua OUI_TYPE_* / DATA_TYPE_* constants (for VIE decode)
 2. PC passive sniff on Ethernet4: capture Beryl's (94:83:c4) VENDOR_SPECIFIC 0x0004 frames
    during an active scan, extract the GL agent/cntr VIE, decode attrs, look for CNTR_PUBKEY.
 => If CNTR_PUBKEY present : controller keypair exists -> two-way ECDH replay can commit a node (option 1 viable).
    If absent             : controller has no keypair (gated) -> option 1 capped at candidate-authorized state."""
import os, sys, json, hashlib, time, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G
from scapy.all import conf

b = BerylSSH()
def bsh(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] onbd.lua VIE constants ==")
CONST = r"""
local o = require 'gl.mesh.onbd'
local function hexs(s) local t={} for i=1,#s do t[#t+1]=string.format('%02x', s:byte(i)) end return table.concat(t) end
for _, k in ipairs({}) do end
-- dump all known constants
local names = {'OUI','OUI_LEN','OUI_TYPE_AGENT_SCAN','OUI_TYPE_CNTR_PUBKEY','OUI_TYPE_BH_SCAN',
 'DATA_TYPE_FACTORY_MAC','DATA_TYPE_PUBKEY','DATA_TYPE_SALT','DATA_TYPE_MODEL','DATA_TYPE_NAME','DATA_TYPE_PRECONFIG_BLOCKED'}
for _, n in ipairs(names) do
  local v = o[n]
  if type(v)=='string' then print(('CONST %s = %s'):format(n, hexs(v)))
  elseif type(v)=='number' then print(('CONST %s = %d'):format(n, v))
  else print(('CONST %s = (nil/%s)'):format(n, type(v))) end
end
print('CONST_DONE')
"""
rc, out, err = b.run("cat > /tmp/_c.lua <<'CEOF'\n%s\nCEOF\n/usr/bin/eco /tmp/_c.lua 2>&1; rm -f /tmp/_c.lua" % CONST, timeout=50)
print(out if out.strip() else "(empty)")

# RPC trigger helper
def rpc_call(m, p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))

print("== [2] sniff Beryl VENDOR_SPECIFIC frames during an active scan ==")
from scapy.all import sniff, Ether, Raw
BERYL_MACS = {"MAC_09","MAC_08"}
captured = []
def pkt_cb(pkt):
    if pkt.haslayer(Ether) and pkt[Ether].type == 0x893a and pkt[Ether].src in BERYL_MACS:
        captured.append(bytes(pkt))
IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
stop = {"run": True}
def run_sniffer():
    t = time.time()
    sniff(iface=IF, timeout=30, filter="ether proto 0x893a", prn=pkt_cb, store=0)
print("trigger scan ...", json.dumps(rpc_call("trigger_onbd_scan", {}))[:50])
p = threading.Thread(target=run_sniffer, daemon=True); p.start()
time.sleep(31); p.join(timeout=5)
print("captured %d i1905 frames from Beryl" % len(captured))

# decode each: find VENDOR_SPECIFIC TLV (type 11), strip to GL gl_ie, list attr types
import struct
def decode_vie(raw):
    # raw = bytes after Ethernet: i1905 CMDU. Walk TLVs.
    i = 0
    out = []
    try:
        # i1905: cmd_type(2) mid(2) flags...; we just scan for the vendor TLV by searching OUI 9483c4
        idx = raw.find(bytes.fromhex("9483c4"))
        if idx < 0:
            return None
        oui = raw[idx:idx+3]
        # I4 gl msg-type, then gl_ie: dd+I4len+type(1)+payload...
        gl_ie = raw[idx+3:]
        attrs = []
        j = 0
        while j + 5 <= len(gl_ie):
            dd = gl_ie[j]; j += 1
            ln = struct.unpack('>I', gl_ie[j:j+4])[0]; j += 4
            if dd == 0:  # attribute
                ttype = gl_ie[j]; j += 1
                plen = ln - 1
                payload = gl_ie[j:j+plen]; j += plen
                attrs.append((ttype, payload.hex()))
            else:  # dd-prefixed data block
                attrs.append((('dd',dd), gl_ie[j:j+ln].hex() if ln else ''))
                j += ln
        return attrs
    except Exception as e:
        return ("ERR", str(e)[:60])

cntr_pub_seen = False
for k, raw in enumerate(captured[:40]):
    d = decode_vie(raw)
    if d is None:
        continue
    if isinstance(d, tuple):
        print("frame%d decode %s" % (k, d)); continue
    attr_types = [a[0] for a in d]
    # print attr type distribution
    print("frame%d attr_types=%s" % (k, attr_types))
    for ttype, p in d:
        if isinstance(ttype, int):
            # DATA_TYPE_PUBKEY=1, FACTORY_MAC=10, SALT=?, MODEL=?  (from constants above)
            pass
        # CNTR_PUBKEY is OUI_TYPE level (part of the I4 msg-type / dd data), so look for a 32-byte pub payload
        if isinstance(ttype, int) and len(p) == 64:
            cntr_pub_seen = True
            print("   candidate CNTR/PUB payload(32B): %s" % p)
print("32-byte pubkey-ish payload seen:", cntr_pub_seen)
b.close()
print("DONE")



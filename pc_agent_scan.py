"""Decode Beryl's OWN i1905 VENDOR_SPECIFIC frame to extract the GL OUI + VIE byte-layout,
then build an OUI_TYPE_AGENT_SCAN join SEARCH (factory_mac + x25519 pubkey) for 193 & 195,
emit it toward Beryl on eth1 (multicast MAC_03), trigger onbd scan, and capture
Beryl's 'adding agent / add nodes success' + the relayed back-and-forth.  All on Beryl's br-lan."""
import os, sys, json, hashlib, time, random, threading
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from scapy.all import conf, sendp
import gl_router as G
from beryl_ssh import BerylSSH

tmpl = json.load(open(r"e:\backup-j-drive-20261126\novel-writing\capture_beacon_frames.json"))
T = bytes.fromhex(tmpl["i1905_mcast"][0][3])          # Beryl 387B i1905 frame
i1905 = T[14:]                                          # i1905 msg (after L2)
print("i1905 msg len:", len(i1905), "| type bytes:", i1905[2:4].hex())

# GL OUI is embedded in Beryl's VENDOR_SPECIFIC TLVs. Grab the 4-byte OUI the way vendor.lua does
# (get_gl_mesh_oui -> pack '>I4'). Search the i1905 body for the GL OUI as a known WiALLY/GL value.
# GL.iNet uses WiALLY OUI 0x0080C2 (i1905) - verify by hunting the 3-byte OUI in the body.
def find_oui(body):
    for cand in (b"\x00\x80\xc2", bytes.fromhex("0080c2")):
        i = body.find(cand)
        if i >= 0:
            return cand.hex(), i
    # fallback: GL router OUI 94:83:c4
    for cand in (b"\x94\x83\xc4",):
        i = body.find(cand)
        if i >= 0:
            return cand.hex(), i
    return None, -1
OUIno, oiu = find_oui(i1905)
print("GL i1905 OUI found in Beryl frame:", OUIno, "@byte", oiu)

# VIE layout inside a VENDOR_SPECIFIC TLV: after OUI, each VIE = [type(1)][len(1)][attrs...]
# parse the first VIE to learn the attr encoding (DATA_TYPE_MAC=6? PUBKEY=1?)
def dump_vies(body, start):
    # body[start] should be OUI(3); VIEs follow
    p = start + 3
    out = []
    while p < len(body) - 1:
        t = body[p]; ln = body[p+1]
        if ln == 0 or p+2+ln > len(body): break
        out.append((p, t, ln, body[p+2:p+2+ln].hex()))
        p = p + 2 + ln
        if len(out) > 6: break
    return out
if oiu >= 0:
    for (p,t,ln,attrs) in dump_vies(i1905, oiu)[:6]:
        print("  VIE @%d type=0x%02x len=%d attrs=%s" % (p, t, ln, attrs[:64]))

b = BerylSSH()
# confirm OUI + DATA_TYPE values from the onbd module constant pool
rc, out, _ = b.run(
    "echo '== GL OUI value =='; strings /usr/local/lib/lua/5.4/gl/mesh/utils-vendor.lua 2>/dev/null | grep -aoE 'GL_MESH_OUI[^a-z]{0,8}' | head -3; "
    "grep -aoE '\\\\x00\\\\x80\\\\xc2|0080c2|00:80:C2' /usr/local/lib/lua/5.4/gl/mesh/*.lua 2>/dev/null | head; "
    "echo '== DATA_TYPE byte values (constant pool) =='; "
    "python3 - <<'PY' 2>/dev/null || true\nimport re,glob\nfor f in glob.glob('/usr/local/lib/lua/5.4/gl/mesh/onbd*.lua'):\n    b=open(f,'rb').read()\n    for name,pat in [('DATA_TYPE_MAC',r'DATA_TYPE_MAC'),]:\n        pass\nPY",
    timeout=40)
print(out if out.strip() else "(empty)")
b.close()
print("DONE")


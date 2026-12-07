"""Find the exact GL.iNet i1905 OUI byte value used in VENDOR_SPECIFIC VIEs.
Sources: (1) Beryl's own TX 89-3a VENDOR_SPECIFIC frame bytes from the capture json,
(2) i1905d binary strings for 'GL_MESH_OUI' assignment, (3) gl-mesh binary.
The OUI appears inside the VENDOR_SPECIFIC TLV body. Print a hex dump of that region so we can
visually identify the OUI + VIE type byte + attrs layout, plus the binary constant."""
import os, sys, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

tmpl = json.load(open(r"e:\backup-j-drive-20261126\novel-writing\capture_beacon_frames.json"))
T = bytes.fromhex(tmpl["i1905_mcast"][0][3])
i1905 = T[14:]
print("== Beryl TX i1905 VENDOR_SPECIFIC frame hex dump ==")
for i in range(0, min(len(i1905), 256), 16):
    row = i1905[i:i+16]
    print("%04x  %s  %s" % (i, row.hex(), "".join(chr(c) if 32 <= c < 127 else "." for c in row)))

b = BerylSSH()
rc, out, _ = b.run(
    "echo '== GL_MESH_OUI value from utils-vendor.lua pool (hex byte) =='; "
    "strings -n 3 /usr/local/lib/lua/5.4/gl/mesh/utils-vendor.lua 2>/dev/null | grep -aoE '(OUI|oui)[^=]{0,4} *= *[^ ]{0,12}' | head -8; "
    "echo '== gl-mesh / i1905d OUI bytes =='; "
    "strings -n 3 /usr/sbin/i1905d /usr/bin/gl-mesh 2>/dev/null | grep -aiE '0080c2|00:80:c2|GL_MESH_OUI' | head; "
    "echo '== OUI_TYPE constants in onbd.lua (raw pool around names) =='; "
    "strings -n 4 /usr/local/lib/lua/5.4/gl/mesh/onbd.lua | grep -aE 'OUI_TYPE|DATA_TYPE|build_vie|gen_x25519' | head -30",
    timeout=50)
print(out if out.strip() else "(empty)")
b.close()
print("DONE")

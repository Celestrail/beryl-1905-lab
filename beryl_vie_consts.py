import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def run(name, cmd, t=50):
    rc,out,err = b.run(cmd, timeout=t)
    print("==== %s ====" % name)
    print(out if out.strip() else "(empty)")
    if err.strip(): print("ERR:", err[:250])
    print()

run("[1] get_gl_mesh_oui - the OUI bytes",
    "grep -anE 'get_gl_mesh_oui|GL_MESH_OUI|gl_mesh_oui' /usr/local/lib/lua/5.4/gl/mesh/utils*.lua /usr/local/lib/lua/5.4/gl/mesh/vendor.lua 2>/dev/null | head; "
    "echo '--- strings around it ---'; strings /usr/local/lib/lua/5.4/gl/mesh/vendor.lua 2>/dev/null | grep -aE '^[0-9a-f]{2} ?[0-9a-f]{2} ?[0-9a-f]{2}|oui|OUI' | head")

run("[2] OUI_TYPE_* byte values (NONE/CNTR_PUBKEY/CNTR_BH/AGEN_AUTH/AGENT_SCAN)",
    "for f in /usr/local/lib/lua/5.4/gl/mesh/onbd.lua /usr/local/lib/lua/5.4/gl/mesh/utils*.lua; do echo \"== $f ==\"; strings \"$f\" 2>/dev/null | grep -aoE 'OUI_TYPE_[A-Z_]+[^ ]{0,6}' | sort -u | head; done; "
    "echo '--- hex literal hunt (OUI type is a single byte) ---'; grep -aE 'OUI_TYPE' /usr/local/lib/lua/5.4/gl/mesh/onbd.lua 2>/dev/null | head")

run("[3] build_pubkey_vie_hex + agent-scan VIE field order/lengths",
    "strings /usr/local/lib/lua/5.4/gl/mesh/onbd.lua 2>/dev/null | grep -aE 'pubkey|factory_mac|DATA_TYPE|pack|Bs1|H32|H6|vie' | head -30")

run("[4] DATA_TYPE_* + x25519 pubkey size (confirm 32 bytes)",
    "strings /usr/local/lib/lua/5.4/gl/mesh/onbd.lua 2>/dev/null | grep -aE 'DATA_TYPE_[A-Z_]+|x25519|32' | head -20; "
    "echo '--- gen_x25519_key / random_bytes ---'; grep -an 'gen_x25519_key' /usr/local/lib/lua/5.4/gl/mesh/*.lua 2>/dev/null | head")

run("[5] does the SEARCH VIE also need model/signal? (candidate fields)",
    "strings /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua 2>/dev/null | grep -aE 'model|signal|name|hostname|factory_mac' | sort -u | head")
b.close()
print("DONE")

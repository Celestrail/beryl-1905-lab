import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def run(name, cmd, t=60):
    rc,out,err = b.run(cmd, timeout=t)
    print("==== %s ====" % name)
    print(out if out.strip() else "(empty)")
    if err.strip(): print("ERR:", err[:250])
    print()

# The onboarding controller decodes a GL vendor IE (gl_ie) out of the AP_AUTOCONFIGURATION_SEARCH.
# Pull: OUI constants, gl_ie / parse_agent_scan_vie field layout, x25519 pubkey handling, VIE builder.
run("[1] OUI + agent-scan constants",
    "grep -anoE 'OUI_TYPE_[A-Z_]+ *= *0?x?[0-9a-fA-F]+|OUI_[A-Z0-9_]+ *= *0?x?[0-9a-fA-F]+' /usr/local/lib/lua/5.4/gl/mesh/*.lua 2>/dev/null | sort -u | head; "
    "echo '--- via strings ---'; for f in /usr/local/lib/lua/5.4/gl/mesh/vendor*.lua /usr/local/lib/lua/5.4/gl/mesh/onbd*.lua /usr/local/lib/lua/5.4/gl/mesh/tlv.lua; do [ -f \"$f\" ] && echo \"== $f ==\" && strings \"$f\" 2>/dev/null | grep -aE 'OUI|AGENT_SCAN|0x00|factory_mac|pubkey|x25519|gl_ie' | head -20; done")

run("[2] gl_ie decode + parse_agent_scan_vie field layout (the VIE bytes)",
    "grep -anE 'gl_ie|parse_agent_scan_vie|agent_scan|factory_mac|pubkey|x25519|direct_candidate|blocked' /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua 2>/dev/null | head -40")

run("[3] vendor IE build/pack helpers (tlv + vendor OUI wrap)",
    "for f in /usr/local/lib/lua/5.4/gl/mesh/vendor*.lua /usr/local/lib/lua/5.4/gl/mesh/tlv.lua; do echo \"== $f ==\"; grep -anE 'add_tlv|pack|OUI|0x0080|vendor|gl_ie|VIE' \"$f\" 2>/dev/null | head -25; done")

run("[4] onbd_controller: the exact lines that build the candidate from a SEARCH (390-420, 500-530)",
    "sed -n '385,420p' /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua 2>/dev/null; echo '-----'; sed -n '500,530p' /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua 2>/dev/null")
b.close()
print("DONE")

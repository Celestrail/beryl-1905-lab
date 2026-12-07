"""Hunt the GL EasyMesh auto-adoption gate: MAC allowlist / onbd config on Beryl."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH

b = BerylSSH()
MAC193 = "MAC_17"
MAC195 = "MAC_24"

# 1) Live GL mesh config (the onboarding allowlist lives here)
rc, out, err = b.run("uci show gl-mesh 2>/dev/null | grep -iE 'onbd|allow|mac|whitel|trust|node'", timeout=20)
print("=== gl-mesh onbd/allowlist uci ===")
print(out.strip() or "(none)")

# 2) The factory-mac source file, if present
rc, out, err = b.run("ls -1 /usr/lib/lua/glinet/mesh/ 2>/dev/null | head; "
                     "grep -rniE 'encrypted_macs|allow.*mac|onbd.*mac|whitelist' /usr/lib/lua/glinet/ 2>/dev/null | head -20", timeout=30)
print("\n=== glinet lua allowlist refs ===")
print(out.strip() or "(none)")

# 3) Does either beacon MAC appear anywhere in the GL config tree?
rc, out, err = b.run("grep -rniE '%s|%s' /etc/config /usr/lib/lua 2>/dev/null | head" % (MAC193, MAC195), timeout=40)
print("\n=== beacon MACs in config ===")
print(out.strip() or "(neither MAC referenced in /etc/config or /usr/lib/lua)")

# 4) GL onbd on-device config file location
rc, out, err = b.run("find /etc /usr/lib /overlay -iname '*onbd*' 2>/dev/null | head; find /usr/lib -iname '*mesh*' -name '*.lua' 2>/dev/null | head", timeout=40)
print("\n=== onbd/mesh files ===")
print(out.strip() or "(none)")

b.close()


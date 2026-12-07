"""Read the i1905d allowlist mechanism on Beryl: mesh_preconfig.lua + lfactory encrypted_macs storage + how it gates adoption."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()

print("==== mesh_preconfig.lua (full) ====")
rc, out, _ = b.run("cat /usr/lib/lua/gl/mesh_preconfig.lua 2>/dev/null", timeout=30)
print(out or "(missing)")

print("\n==== lfactory encrypted_macs reader/writer (grep) ====")
rc, out, _ = b.run(
    "grep -rniE 'encrypted_mac|get_encrypted_macs|set_encrypted_macs' /usr/lib/lua/ /etc/ 2>/dev/null | head -30",
    timeout=40)
print(out or "(no encrypted_macs refs found)")

print("\n==== factory storage for encrypted macs (where on disk) ====")
rc, out, _ = b.run(
    "grep -rniE 'encrypted_macs|enc_mac|factory.*mac|mac.*whitelist|join_whitelist|onbd.*allow' /usr/lib/lua/gl/ 2>/dev/null | grep -viE 'mesh_preconfig.lua:19|mesh_preconfig.lua:52' | head -25",
    timeout=40)
print(out or "(none)")

print("\n==== factory / gl-mesh data files that hold MAC lists ====")
rc, out, _ = b.run(
    "ls -la /etc/factory /etc/glinet /etc/config/gl-mesh /etc/gl-mesh* 2>/dev/null; "
    "echo ---; for f in /etc/factory/* /etc/glinet/*; do [ -f \"$f\" ] && echo \"== $f ==\" && grep -aiE 'ac:8f|e0:1f|ALCLB|serial' \"$f\" 2>/dev/null; done | head -40",
    timeout=40)
print(out or "(none)")

print("\n==== i1905d config file / its allowed-macs source ====")
rc, out, _ = b.run(
    "find /etc /overlay /etc/config -iname '*i1905*' -o -iname '*prplmesh*' 2>/dev/null; "
    "echo ---; cat /etc/config/i1905d 2>/dev/null; cat /etc/i1905d.conf 2>/dev/null | head -40; "
    "echo ---strings---; strings /usr/sbin/i1905d 2>/dev/null | grep -iE 'whitelist|allow|enc_mac|join_mac|serial' | head -20",
    timeout=40)
print(out or "(none)")

b.close()
print("DONE")

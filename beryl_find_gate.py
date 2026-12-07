"""Find the gate driving the per-second 'restore backhaul BSS access / iwpriv rax3 AccessPolicy' loop,
so we can blacklist rax3. Read-only this turn: (1) is gl main.lua text or bytecode? (2) the
restore-backhaul code + any uci option gate; (3) strings in the gl-mesh binary for backhaul/bss/
skip/blacklist option names; (4) init script uci keys."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()

rc, out, _ = b.run(
    "echo '== gl lua: text or bytecode? =='; "
    "for f in main.lua mesh_core.lua amx.lua; do "
    "  echo -n \"$f: \"; file /usr/lib/lua/gl/$f 2>/dev/null; "
    "  head -c 16 /usr/lib/lua/gl/$f 2>/dev/null | od -An -tx1 | head -1; "
    "done; "
    "echo '== main.lua head (if text) =='; head -n 40 /usr/lib/lua/gl/main.lua 2>/dev/null",
    timeout=45)
print(out)

rc, out, _ = b.run(
    "echo '== gl-mesh binary strings: backhaul/bss/restore/skip/blacklist option names =='; "
    "BIN=$(ls /usr/sbin/gl-mesh /usr/bin/gl-mesh 2>/dev/null | head -1); echo \"BIN=$BIN\"; "
    "strings $BIN 2>/dev/null | grep -iE 'backhaul|bbss|restore|skip|blacklist|access.?policy|onb_' | head -30; "
    "echo '== gl-mesh init: uci keys it reads =='; "
    "grep -aoE \"get_first ?'[a-z_0-9]+'|config_get[a-z_]* ?'[a-z_0-9]+'|uci get gl-mesh[^|;&|]*|option [a-z_0-9]+\" /etc/init.d/gl-mesh 2>/dev/null | sort -u | head -40",
    timeout=45)
print(out)
b.close()
print("DONE")

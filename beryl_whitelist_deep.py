"""Targeted: gl-mesh lua under /usr/lib/lua/gl, i1905d binary strings, init script keys. No find /."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
rc, out, _ = b.run(
    "echo '== /usr/lib/lua/gl =='; ls -la /usr/lib/lua/gl/ 2>/dev/null; "
    "echo '== whitelist/adopt/serial gating =='; "
    "grep -rinE 'whitelist|white_list|adopt|new_join|onb_|serial|join_mac' /usr/lib/lua/gl/ 2>/dev/null | head -30; "
    "echo '== restore backhaul / AccessPolicy code =='; "
    "grep -rn 'restore backhaul' /usr/lib/lua/gl/ 2>/dev/null | head -5; "
    "grep -rn 'AccessPolicy' /usr/lib/lua/gl/ 2>/dev/null | head -10",
    timeout=60)
print(out)

rc, out, _ = b.run(
    "echo '== i1905d strings: onb/adopt/join/wps config =='; "
    "strings /usr/sbin/i1905d | grep -iE 'onb|adopt|wps|join' | head -40; "
    "echo; echo '== gl-mesh init option keys =='; "
    "grep -aoE \"get_first '[^']*'|config_get[a-z_]* '%s?[^']*'[a-z]*\" /etc/init.d/gl-mesh 2>/dev/null | sort -u | head -40",
    timeout=40)
print(out)
b.close()
print("DONE")

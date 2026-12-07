"""SSH deep-dive on Beryl i1905d/gl-mesh Lua: find the adopt/whitelist logic.
(A) locate i1905d.lua + gl-mesh lua, (B) grep for whitelist/adopt/serial/vendor gating,
(C) dump new_join_confirmed usage + onb code exchange, (D) i1905d.conf / etc config files."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()

rc, out, _ = b.run(
    "echo '== (A) files =='; "
    "ls -la /usr/sbin/i1905d /usr/bin/i1905d 2>/dev/null; "
    "find / -name 'i1905d*' -not -path '*/proc/*' 2>/dev/null | head -20; "
    "echo; echo '== i1905d.conf / etc =='; "
    "find /etc -iname '*i1905*' -o -iname '*mesh*' 2>/dev/null | grep -v /tmp | head -20; "
    "cat /etc/i1905d.conf 2>/dev/null | head -40",
    timeout=40)
print(out)

rc, out, _ = b.run(
    "echo '== (B) adopt/whitelist gating in lua =='; "
    "LUA=$(find /usr /sbin /usrbin /rom -name 'i1905d*.lua' 2>/dev/null | head -3); "
    "echo \"lua files: $LUA\"; "
    "for f in $LUA; do echo \"--- $f ---\"; "
    "grep -anE 'whitelist|white_list|adopt|new_join_confirmed|onb|serial|vendor|ALCL' $f 2>/dev/null | head -40; done",
    timeout=40)
print(out)

rc, out, _ = b.run(
    "echo '== (C) gl-mesh lua (controller side) =='; "
    "GLM=$(find /usr -iname '*gl-mesh*' -name '*.lua' 2>/dev/null | head -5); "
    "echo \"files: $GLM\"; "
    "for f in $GLM; do echo \"--- $f ---\"; "
    "grep -anE 'whitelist|adopt|new_join|onboard|wps' $f 2>/dev/null | head -30; done",
    timeout=40)
print(out)

rc, out, _ = b.run(
    "echo '== (D) i1905d runtime config/env =='; "
    "cat /var/etc/i1905d* 2>/dev/null | head; "
    "ls /etc/config/ | head -40; "
    "uci show | grep -aiE 'i1905|mesh' | head -30",
    timeout=40)
print(out)
b.close()
print("DONE")

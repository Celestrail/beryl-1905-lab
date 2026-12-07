"""Beryl GL overlay recon: exact GL.iNet firmware version, /etc/glinet tree, GL daemons,
and whether the gl-mesh / i1905d Lua ships as SOURCE or COMPILED bytecode on the box."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def bsh(cmd, t=45):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] exact GL.iNet firmware version ==")
print(bsh("cat /etc/glinet/version 2>/dev/null; cat /etc/glinet/firmware_version 2>/dev/null; "
          "uci get gl-inet.fw_version 2>/dev/null; cat /etc/fw_version 2>/dev/null; "
          "echo '--- gl-inet uci ---'; uci show gl-inet 2>/dev/null | head; "
          "echo '--- /etc/glinet ---'; ls -la /etc/glinet/ 2>/dev/null | head"))

print("== [2] GL daemons / services present (the 'luxuries') ==")
print(bsh("ls -1 /etc/init.d/ | sort | head -60; echo '--- running eco/GL procs ---'; "
          "ps -w 2>/dev/null | grep -aiE 'eco|glinet|i1905d|gl-mesh|wld|wpa|netifyd' | grep -v grep | head -30"))

print("== [3] mesh/i1905 Lua: SOURCE vs compiled bytecode on box ==")
print(bsh("for f in /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua /usr/local/lib/lua/5.4/gl/mesh/core.lua /usr/sbin/i1905d; do "
          "  echo \"--- $f ---\"; file \"$f\" 2>/dev/null | head -1; head -c 20 \"$f\" 2>/dev/null | od -An -tx1 | head -1; done; "
          "echo '--- is there a .lua SOURCE (lua 5.x magic) vs bytecode (LuaT) ---'; "
          "head -c 8 /usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua 2>/dev/null | od -An -c | head -1"))

print("== [4] wld backhaul-BSS-restore source (the annoyance) ==")
print(bsh("grep -rl 'restore backhaul BSS access\\|set AccessPolicy\\|bbss5g' /etc/init.d /etc/uci-defaults /usr/lib/lua 2>/dev/null | head; "
          "echo '--- wld config ---'; ls -la /etc/amx/ 2>/dev/null | head; cat /etc/amx/wld/wld.conf 2>/dev/null | head -20"))

print("== [5] the onboarding-gate data source (factory-mac preconfig store) ==")
print(bsh("ls -la /etc/glinet/gl-mesh* /etc/gl-mesh* /var/lib/gl-mesh* 2>/dev/null; "
          "grep -rliE 'factory_mac|preconfig|direct_candidate' /etc /var/lib 2>/dev/null | head; "
          "echo '--- /etc/config list ---'; ls /etc/config/ | head -40"))
b.close()
print("DONE")

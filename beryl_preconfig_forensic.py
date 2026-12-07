"""Forensics on the embedded gl.mesh.preconfig:
 [1] file types of gl-mesh / i1905d mains; if gl-mesh is a Lua script, dump its preconfig/preload code
 [2] strings of i1905c.so (8KB, loaded by gl-mesh) + amx/core.so for 'preconfig'
 [3] backing store hunt: /tmp + /var/lib + /etc gl-mesh node/preconfig data files
 [4] any readable .lua under gl/mesh that mentions preconfig (bytecode strings count too)"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=90):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] gl-mesh / i1905d: binary or Lua script? ==")
print(bsh("for f in /usr/sbin/gl-mesh /usr/sbin/i1905d /usr/sbin/gl-mesh-old-ip-guard; do "
          "echo \"--- $f ---\"; head -c 64 \"$f\" | od -c | head -4; done", t=40))
print("--- if gl-mesh is text: preconfig-related lines ---")
print(bsh("if head -c 2 /usr/sbin/gl-mesh | grep -aq '#!'; then echo LUA_SCRIPT; "
          "grep -an 'preconfig\\|preload\\|allowed_factory' /usr/sbin/gl-mesh | head -30; "
          "else echo NATIVE; fi", t=30))

print("== [2] i1905c.so + amx core .so: preconfig strings ==")
print(bsh("echo '--- i1905c.so ---'; strings /usr/local/lib/lua/5.4/gl/mesh/i1905c.so 2>/dev/null | grep -aiE 'preconfig|allowed|factory|package.preload|_M\\b' | head -15; "
          "echo '--- amx/core.so ---'; strings /usr/local/lib/lua/5.4/gl/mesh/amx/core.so 2>/dev/null | grep -aiE 'preconfig|allowed_factory|onbd_nodes|node_mac' | head -15; "
          "echo '--- i1905d native (any preconfig) ---'; strings /usr/sbin/i1905d 2>/dev/null | grep -aiE 'preconfig|allowed_factory' | head -8", t=60))

print("== [3] backing store hunt (node/preconfig data on disk) ==")
print(bsh("ls -la /tmp/ | grep -aiE 'mesh|preconfig|gcom' | head -15; "
          "ls -la /var/lib/ 2>/dev/null | grep -aiE 'mesh|preconfig' | head; "
          "ls -la /tmp/gcom /etc/gcom 2>/dev/null | head -15; "
          "find /tmp /var/lib /etc /rom -maxdepth 3 -iname '*preconfig*' 2>/dev/null | head; "
          "echo '--- /tmp/lib ---'; ls /tmp/lib/ 2>/dev/null | head -20", t=60))

print("== [4] gl/mesh readable sources mentioning preconfig ==")
print(bsh("for f in /usr/local/lib/lua/5.4/gl/mesh/*.lua; do "
          "if strings \"$f\" 2>/dev/null | grep -qa 'gl.mesh.preconfig\\|preconfig_info\\|precfg'; then "
          "echo \"HIT: $f\"; strings \"$f\" | grep -aiE 'precfg|preconfig' | sort -u | head -8; fi; done; "
          "echo '--- main gl-mesh script head (if native, check eco wrapper) ---'; "
          "cat /etc/init.d/gl-mesh | grep -an 'command\\|gl-mesh\\|preload' | head -8", t=90))

b.close()
print("DONE")

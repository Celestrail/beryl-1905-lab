"""Diagnose why set_encrypted_macs returns false; find the on-disk encrypted-mac store."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def run(name, cmd, t=40):
    rc, out, err = b.run(cmd, timeout=t)
    print("==== %s ====" % name)
    print(out if out.strip() else "(empty)")
    if err.strip(): print("ERR:", err[:300])
    print()

# A) direct C-level introspection: type + value of set_encrypted_macs, and read-back after
run("[A] direct set_encrypted_macs introspection",
    "cat > /tmp/_d.lua <<'EOF'\n"
    "package.path='/usr/lib/lua/?.lua;'..package.path\n"
    "package.cpath='/usr/lib/lua/?.so;'..package.cpath\n"
    "local lf=require'lfactory'\n"
    "local m=lf.get_encrypted_macs()\n"
    "print('get type', type(m), 'count', (m and #m) or 0)\n"
    "local r=lf.set_encrypted_macs({'MAC_19'})\n"
    "print('set type', type(r), 'value', tostring(r))\n"
    "local m2=lf.get_encrypted_macs() or {}\n"
    "print('after count', #m2)\n"
    "for i,x in ipairs(m2) do print('  ', x) end\n"
    "EOF\nlua /tmp/_d.lua 2>&1; rm -f /tmp/_d.lua")

# B) where does write_gl_encrypted_macs persist? find the factory/mesh data file
run("[B] find encrypted-mac store on disk",
    "strings /usr/lib/lua/lfactory.so | grep -iE 'encrypted_mac|enc_mac|/etc/|/tmp/|/overlay/|\\.dat|\\.json|gl_' | head -25; "
    "echo '--- grep source of lfactory writer if readable ---'; "
    "find /usr/lib -iname 'lfactory*' 2>/dev/null; "
    "grep -rniaE 'write_gl_encrypted_macs|read_gl_encrypted_macs' /usr/lib/lua/ 2>/dev/null | head")

# C) any gl-mesh / factory data dir with a macs file
run("[C] gl-mesh data dirs + any mac list files",
    "ls -la /etc/glinet/ 2>/dev/null | head; ls -la /etc/gl-mesh* 2>/dev/null; "
    "find /etc /tmp /overlay -maxdepth 3 -iname '*mac*' -o -iname '*factory*' -o -iname '*mesh*' 2>/dev/null | grep -viE 'macfilter|macvlan' | head -25")

# D) correct service restart (with full PATH) and confirm i1905d still running
run("[D] service restart w/ full PATH",
    "export PATH=/usr/sbin:/usr/bin:/sbin:/bin:/usr/local/bin; which service; service i1905d restart 2>&1; service gl-mesh restart 2>&1; sleep 3; ps -w | grep -E 'i1905d|gl-mesh' | grep -v grep")
b.close()
print("DONE")


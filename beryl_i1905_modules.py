"""Dump Beryl's i1905/multiap Lua modules to find: exact OIDs, which CMDU (type+OID+content)
makes a foreign MAC register as a joiner (wpslist / node_add), and how node_add proceeds."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def run(name, cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    print("==== %s ====" % name)
    print(out if out.strip() else "(empty)")
    if err.strip(): print("ERR:", err[:200])
    print()

run("[0] locate the gl.mesh i1905/multiap module files",
    "ls -la /usr/lib/lua/gl/mesh/ 2>/dev/null; ls -la /usr/lib/lua/gl/ 2>/dev/null | head -30")

run("[1] OID constants / root OID in i1905 + multiap + utils-vendor",
    "grep -anE '30933|oid|OID|0x2b|1\\.3\\.6' /usr/lib/lua/gl/mesh/i1905*.lua /usr/lib/lua/gl/mesh/multiap*.lua /usr/lib/lua/gl/mesh/utils-vendor*.lua 2>/dev/null | head -40")

run("[2] association / node_add / wpslist logic",
    "grep -anE 'assoc|node_add|wps|join|add_node|register|SID|AL_identifier|al_identifier' /usr/lib/lua/gl/mesh/i1905*.lua /usr/lib/lua/gl/mesh/multiap*.lua 2>/dev/null | head -50")

run("[3] what RX CMDU type + OIDs i1905d reacts to (handle_1905_msg dispatch)",
    "strings /usr/sbin/i1905d | grep -aB2 -A2 'ASSOCIATION_STATUS_NOTIFICATION' | head -20; "
    "echo '--- gl.mesh.i1905: rx handler + subscribe keys ---'; "
    "grep -anE 'SUBSCRIBE|subscribe|on_rx|handler|TOPOLOGY|ASSOCIATION|VENDOR|0x000' /usr/lib/lua/gl/mesh/i1905*.lua 2>/dev/null | head -40")

run("[4] dump i1905.lua in full (it is small-ish) - head 120 lines",
    "wc -l /usr/lib/lua/gl/mesh/i1905*.lua 2>/dev/null; head -120 /usr/lib/lua/gl/mesh/i1905.lua 2>/dev/null")
b.close()
print("DONE")

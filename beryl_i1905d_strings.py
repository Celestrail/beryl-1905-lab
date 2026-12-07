"""Extract i1905d embedded Lua gating (strings on the binary) + diff the adopt/spoof config backups
+ read the prplmesh ACL json."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()

rc, out, _ = b.run(
    "echo '== i1905d binary: vendor/serial/whitelist gating =='; "
    "strings /usr/sbin/i1905d | grep -iE 'whitelist|white_list|adopt|new_join|onb_|serial|vendor|ALCL|nok|skip|reject|deny' | head -50; "
    "echo; echo '== i1905d binary: lua function names around onboarding =='; "
    "strings /usr/sbin/i1905d | grep -iE 'function|onboard|wps|scan|join' | head -40",
    timeout=60)
print(out)

rc, out, _ = b.run(
    "echo '== diff gl-mesh.bak.adopt vs current =='; "
    "diff /etc/config/gl-mesh.bak.adopt.1796455819 /etc/config/gl-mesh 2>/dev/null; "
    "echo '(blank = identical)'; "
    "echo; echo '== diff gl-mesh.bak.spoof vs current =='; "
    "diff /etc/config/gl-mesh.bak.spoof /etc/config/gl-mesh 2>/dev/null; "
    "echo '(blank = identical)'",
    timeout=40)
print(out)

rc, out, _ = b.run(
    "echo '== prplmesh ACL json =='; cat /etc/acl/admin/prplmesh.json 2>/dev/null; "
    "echo; echo '== other acl files for mesh/wps =='; "
    "ls /etc/acl/ 2>/dev/null; "
    "grep -rilE 'wps|adopt|onb' /etc/acl/ 2>/dev/null | head",
    timeout=40)
print(out)

rc, out, _ = b.run(
    "echo '== i1905d process cmdline + open files =='; "
    "cat /proc/$(pidof i1905d)/cmdline 2>/dev/null | tr '\\0' ' '; echo; "
    "ls -la /proc/$(pidof i1905d)/cwd 2>/dev/null; "
    "echo '== any .lua on disk anywhere =='; "
    "find / -name '*.lua' 2>/dev/null | grep -viE 'lua5?/|luci/model|lua/cjson|luarocks' | head -15",
    timeout=60)
print(out)
b.close()
print("DONE")

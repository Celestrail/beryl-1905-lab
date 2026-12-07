"""beryl_gl_iswld.py - READ-ONLY.
 [1] is_wld_path definition (line-precise)
 [2] what path string does core.lua pass for the DM GET of WiFi.Initialized
 [3] any 'usp' or 'pwhm' lines in gl-mesh log (was USP connect ever attempted?)
 [4] USP auth dirs: /var/run/usp/sockets/authenticated/*  (does it exist?)
 [5] guard + health
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=90):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

A = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/amx.lua"
C = "/opt/mtkmesh/island/usr/local/lib/lua/5.4/gl/mesh/core.lua"

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=40)[0])

print("\n== [1] is_wld_path def + call sites in amx.lua ==")
out = R("grep -n 'is_wld_path' " + A, t=20)[0]
print(out)
# find the def line
lines = out.split("\n")
for l in lines:
    if "=" in l and "function" not in l and "local" not in l:
        continue
    if "local function" in l or "local is_wld_path" in l:
        ln = l.split(":")[0]
        ln = int(ln) if ln.strip().isdigit() else 0
        if ln:
            print("--- def body ---")
            print(R("sed -n " + str(ln) + "," + str(ln+8) + "p " + A, t=20)[0])

# also: maybe is_wld_path is defined as a pattern match
print(R("grep -n -B2 -A8 'is_wld_path' " + A + " | head -40", t=20)[0])

print("\n== [2] core.lua: what path does it pass for DM GET of Initialized ==")
out2 = R("grep -n -B3 -A3 'Initialized\\|amx_get_dm\\|query initialized' " + C + " | head -60", t=30)[0]
print(out2)

print("\n== [3] gl-mesh log: any usp/pwhm lines ==")
print(R("grep -ai 'usp\\|pwhm\\|reconnect.*usp\\|connect.*usp\\|core.connect' /var/log/gl-mesh | tail -20", t=30)[0])
print("(no output = USP connect was NEVER attempted; all DM reads silently fell through to ubus)")

print("\n== [4] USP auth dirs on Beryl ==")
print(R("ls -la /var/run/usp/ 2>&1; echo ---; ls -la /var/run/usp/sockets/ 2>&1; echo ---; ls -la /var/run/usp/sockets/authenticated/ 2>&1", t=30)[0])

print("\n== [5] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-ISWLD (is_wld_path('WiFi')=true? / usp auth missing? / which path string core.lua uses?)")
b.close()

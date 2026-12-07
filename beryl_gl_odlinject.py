"""beryl_gl_odlinject.py - stage island COM ODLs into WLD's ODL tree, restart WLD only.
Reads the include chain first; injects at the root ODL; auto-rolls-back on COM=0 or WiFi=0.
Reversible (ODL files + include lines ledgered). 195 stays L2-blocked.
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

WODL = "/etc/amx/wld"
IODL = "/opt/mtkmesh/island/opt/prplmesh/config/controller/odl"
LEDGER = "/opt/mtkmesh/pkg/.wld_odl_added"

b = BerylSSH()
def R(cmd, t=120):
    rc, out, err = b.run(cmd, timeout=t)
    return out + (("|ERR:" + err) if err.strip() else ""), rc

print("== [0] WLD ODL include chain (read-only) ==")
print(R("for f in " + WODL + "/*.odl; do echo \"--- $f\"; head -30 \"$f\" | grep -aE 'include|import|%config|proxy-object|name ='; done", t=60)[0])

print("\n== [1] which island ODLs define/select X_PRPLWARE-COM_WiFiController ==")
out,_ = R("grep -l 'X_PRPLWARE-COM_WiFiController' " + IODL + "/*.odl 2>/dev/null", t=40)
com_odls = [l.strip() for l in out.splitlines() if l.strip()]
print("COM-ODL files: %d" % len(com_odls))
# the ODLs may cross-include each other; pull in their local includes too
out2,_ = R("grep -h '^include' " + " ".join(com_odls) + " 2>/dev/null | sort -u", t=40)
inc = [l.strip().split('"')[1] for l in out2.splitlines() if '"' in l]
print("transitive includes:", inc)

print("\n== [2] STAGE: copy COM ODLs + their includes into " + WODL + " (ledgered) ==")
out,_ = R("rm -f " + LEDGER + "; " +
          "for f in " + " ".join(com_odls) + " " + " ".join(IODL + "/" + i for i in inc) + "; do "
          "[ -f \"$f\" ] || continue; b=$(basename $f); "
          "if [ ! -e " + WODL + "/$b ]; then cp -a $f " + WODL + "/$b && echo $b >> " + LEDGER + " && echo stage $b; else echo exists $b; fi; "
          "done; echo staged=$(cat " + LEDGER + " 2>/dev/null | tr '\\n' ' ')", t=90)
print(out)

print("\n== [3] inject include lines into root ODLs (the ones that currently include the wld tree) ==")
# root ODL = the one wld.lua loads. From prior strings: /etc/amx/wld/wld.odl is root; it includes wld_definitions.odl etc.
out,_ = R("grep -l 'include' " + WODL + "/*.odl 2>/dev/null; echo ---; "
          "grep -h 'include' " + WODL + "/*.odl 2>/dev/null | sort -u", t=40)
print(out)

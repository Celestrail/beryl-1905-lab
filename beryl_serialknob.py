"""Can Beryl change the serial it broadcasts? Ground truth:
 1) uci show gl-mesh + prplmesh - look for serial/bsgs/onboard/writer knobs
 2) i1905.lua + gl/mesh source: where does serial_number come from (UCI vs derived vs empty)?
    grep get_gl_mesh_oui / get_device_mac / serial_number / alcl / bsgs / OUI_INTEL
 3) capture Beryl's OWN 89-3a/BSGS frames on br-lan (where 193 now plugs) + dump serial
    in the payload - does it carry ALCL? the GL SN? or nothing?"""
import os, sys, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()

rc,out,_ = b.run("uci show gl-mesh 2>/dev/null", timeout=15)
print("==== uci gl-mesh ====")
print(out.strip() or "(empty)")
rc,out,_ = b.run("uci show prplmesh 2>/dev/null | grep -iE 'serial|bsgs|oui|alcl|onboard|mode' | head -20", timeout=15)
print("\n==== prplmesh serial/oui knobs ====")
print(out.strip() or "(none)")

LUA = "/usr/local/lib/lua/5.4/gl/mesh"
rc,out,_ = b.run("head -5 %s/i1905.lua 2>/dev/null; echo ---; wc -l %s/i1905.lua 2>/dev/null" % (LUA,LUA), timeout=15)
print("\n==== i1905.lua head ====")
print(out.strip() or "(compiled/empty)")
rc,out,_ = b.run("strings %s/i1905.lua 2>/dev/null | grep -iE 'serial|alcl|bsgs|oui|gl_mesh_oui|get_device' | head -20" % LUA, timeout=20)
print("i1905.lua serial/oui strings:", out.strip() or "(none)")

rc,out,_ = b.run("grep -rn -iE 'get_gl_mesh_oui|serial_number|alcl|bsgs' %s 2>/dev/null | head -25" % LUA, timeout=25)
print("\n=== serial source across gl/mesh ====")
print(out.strip() or "(none)")

# where is serial populated - look for uci_get / get_uci near serial
rc,out,_ = b.run("grep -rn -iE 'serial' %s 2>/dev/null | grep -iE 'uci|get|set|read|value' | head -20" % LUA, timeout=25)
print("\n=== serial read/write in gl/mesh ====")
print(out.strip() or "(none)")

# capture Beryl's own BSGS on the segment 193 plugs into
rc,out,_ = b.run("timeout 30 tcpdump -i br-lan -s 300 'ether proto 0x89-3a' 2>/dev/null | head -c 14000", timeout=60)
dump = out
print("\n==== Beryl-side 89-3a on br-lan (30s) ====")
print(dump.strip()[:3000] if dump.strip() else "(NO 89-3a on br-lan in 30s)")
if dump.strip():
    lines = [l for l in dump.splitlines() if "0b0197" in l.lower() or "ALCL" in l or "a2831544" in l.lower()]
    print("BSGS/ALCL/GLserial lines:", len(lines))
    for l in lines[:12]:
        print("  ", l[:200])
    alc = sorted(set(re.findall(r"ALCL[A-Za-z0-9]{4,16}", dump)))
    glser = "a2831544f5fdb6ed" in dump.lower()
    print("ALCL strings:", alc or "(none)", "| GL serial present:", glser)
b.close()
print("\nDONE")

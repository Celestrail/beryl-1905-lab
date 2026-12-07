"""beryl_gl_sockmap2.py - READ-ONLY. Correct socket map: join /proc/net/unix inodes -> paths
per process (all on-device, fast), + the ODL %config blocks that define each socket's role,
+ which DM/usp backend modules each process actually dlopened (/proc/maps).
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=120):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
def pids(pat):
    out,_ = R("ps | grep " + repr(pat) + " | grep -av grep | awk '{print $1}' | tr '\\n' ' '", t=30)
    return [p for p in out.split() if p.strip().isdigit()]

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=40)[0])
amx = pids("island/usr/bin/amxrt"); wld = pids("boot_wld"); gl = pids("boot_glmesh"); i19 = pids("boot_i1905d")
ub = pids("ubusd")
print("amxrt:", amx, "wld:", wld, "gl:", gl, "i19:", i19, "ubusd:", ub)

MAP_CMD = ("awk 'NR>1 && $7!=\"\" {print $6\" \"$5\" \"$7}' /proc/net/unix > /tmp/unix_map; "
           "for p in {amx} {wld} {gl} {i19} {ub}; do echo \"--- pid $p ($(cat /proc/$p/cmdline 2>/dev/null | tr '\\0' ' ' | cut -c1-40)) ---\"; "
           "for fd in /proc/$p/fd/*; do l=$(readlink \"$fd\" 2>/dev/null); case \"$l\" in socket:*) ino=${l#socket:}; ino=${ino%\\]; "
           "st=$(awk -v i=$ino '$1==i {print \"state=\"$2}' /tmp/unix_map); "
           "pa=$(awk -v i=$ino '$1==i {print $3}' /tmp/unix_map); echo \"  fd=${l#*\\[} ${pa} ${st}\"; "
           "esac; done; done") .replace("{amx}", str(amx[0]) if amx else "0").replace("{wld}", str(wld[0]) if wld else "0") \
   .replace("{gl}", str(gl[0]) if gl else "0").replace("{i19}", str(i19[0]) if i19 else "0").replace("{ub}", str(ub[0]) if ub else "0")
# the ${...} inside is literal for ash (parameter expansion of shell vars is NOT what we want); replace with direct inlines
MAP_CMD = MAP_CMD.replace("$p", str(pids("island/usr/bin/amxrt")[0] if amx else "0"))
print("\n== [1] per-process socket map (inode -> path -> state) ==")
print(R(MAP_CMD, t=90)[0])

print("\n== [2] ODL %config: who listens/where ==")
print("device-info.odl:", R("cat /etc/amx/device-info/device-info.odl", t=30)[0])
print("wld.odl %config:", R("sed -n '1,24p' /etc/amx/wld/wld.odl", t=30)[0])

print("\n== [3] which DM/usp backend modules each process dlopened ==")
for label, p in (("amxrt", amx[0] if amx else None), ("wld", wld[0] if wld else None),
                 ("gl", gl[0] if gl else None), ("i19", i19[0] if i19 else None)):
    if not p:
        print("%s: (none)" % label); continue
    out = R("grep -aoE 'mod-[a-z-]+\\.so|libamx[a-z]+\\.so[^ ]*' /proc/%s/maps 2>/dev/null | sort -u | tr '\\n' ' '" % p, t=40)[0]
    print("%-6s dlopened: %s" % (label, out.strip() or "(none - native libs only)"))

print("\n== [4] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-SOCKMAP2 (every socket's ends + which ODL/module should connect them; the missing end = the single bridge)")
b.close()

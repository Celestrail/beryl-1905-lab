"""beryl_gl_vessels.py - READ-ONLY. Correct unix-socket topology for the GL AMX/DM chain.
Push one on-device /tmp/smap.sh (no Python string-escaping), run it, read the ODL %config blocks
and each process's dlopen'd DM/usp modules. Answers: which proc LISTENS on pwhm_usp.sock /
ubus.sock / uds_broker, which CONNECTS, and whether the two ends meet. No restarts, no writes.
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

SMAP = r"""#!/bin/sh
awk 'NR>1 && NF>=7 { print $6" "$5" "$7 }' /proc/net/unix > /tmp/unix_map.txt
echo "=== GL-relevant /proc/net/unix lines (inode state path) ==="
grep -E 'pwhm_usp|ubus|uds_broker|beerocks|amx' /proc/net/unix | sed 's/^/  /'
echo
echo "=== per-pid socket fd map (inode -> state,path from unix_map) ==="
for p in "$@"; do
  cmd=$(tr '\0' ' ' < /proc/$p/cmdline 2>/dev/null | cut -c1-58)
  echo "--- pid $p : $cmd ---"
  for fd in /proc/$p/fd/*; do
    l=$(readlink "$fd" 2>/dev/null)
    case "$l" in
      socket:\[*\])
        ino=${l#socket:\[}; ino=${ino%]}
        st=$(awk -v i=$ino '$1==i {print $2; exit}' /tmp/unix_map.txt)
        pa=$(awk -v i=$ino '$1==i {print $3; exit}' /tmp/unix_map.txt)
        echo "  ${fd##*/} inode=$ino state=$st path=${pa:-<none>}"
      ;;
    esac
  done
done
"""

print("== [0] guard + pids ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=40)[0])
amx = pids("island/usr/bin/amxrt"); wld = pids("boot_wld"); gl = pids("boot_glmesh")
i19 = pids("boot_i1905d"); ub = pids("ubusd")
print("amxrt:", amx, "wld:", wld, "gl:", gl, "i19:", i19, "ubusd:", ub)

# push the script, then run it passing the pids as args
c = b.client if b.client else b.connect()
s,o,e = c.exec_command("cat > /tmp/smap.sh", timeout=40)
s.write(SMAP.encode()); s.flush(); s.channel.shutdown_write()
s.close()
plist = " ".join([str(amx[0]) if amx else "0", str(wld[0]) if wld else "0",
                  str(gl[0]) if gl else "0", str(i19[0]) if i19 else "0", str(ub[0] if ub else "0")])
print("\n== [1] unix socket map ==")
print(R("sh /tmp/smap.sh " + plist, t=90)[0])

print("\n== [2] ODL %config (listen/uri declarations) ==")
print("--- device-info.odl ---")
print(R("cat /etc/amx/device-info/device-info.odl", t=30)[0])
print("--- wld.odl (head 24) ---")
print(R("sed -n '1,24p' /etc/amx/wld/wld.odl", t=30)[0])

print("\n== [3] dlopen'd DM/usp backend modules per proc ==")
for label, p in (("amxrt", amx[0] if amx else None), ("wld", wld[0] if wld else None),
                 ("gl", gl[0] if gl else None), ("i19", i19[0] if i19 else None)):
    if not p:
        print("%-5s: (none)" % label); continue
    out = R("grep -aoE 'mod-[a-z0-9-]+\\.so|libamx[a-z0-9]+\\.so[^ ]*' /proc/%s/maps 2>/dev/null | sort -u | tr '\\n' ' '" % p, t=40)[0]
    print("%-5s dlopened: %s" % (label, out.strip() or "(no GL amx/dm .so in maps)"))

print("\n== [4] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-VESSELS (each socket's two ends + which ODL/module should join them -> the one missing vessel)")
b.close()

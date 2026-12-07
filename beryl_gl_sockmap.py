"""beryl_gl_sockmap.py - READ-ONLY. Map every AMX/ubus/usp/beerocks unix socket to its two ends:
 who LISTENS, who CONNECTS. Build inode->(path,state) from /proc/net/unix, then for each GL
 process list fd -> socket:[inode] -> path+state. Answer: does the DM link (amxrt <-> WLD via
 pwhm_usp.sock) actually connect? Does gl-mesh DM-read reach amxrt?
 state col: 1=LISTEN, 3=CONNECTED, 0=CLOSED/UNUSED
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
print("amxrt:", amx, "wld:", wld, "gl:", gl, "i19:", i19, "ubusd:", pids("ubusd"))

# Build the unix-socket table: "inode path state"  (state = 2nd-to-1 col, path = last)
# /proc/net/unix line: num refcnt protocol type state inode path
table = R("cat /proc/net/unix 2>/dev/null | tail -n +2 | awk 'NF>6 && $6!=\"0\" {print $6\" \"$5\" \"$7}' ", t=40)[0]
iname = {}   # inode -> state
ipath = {}   # inode -> path
for ln in table.splitlines():
    p = ln.split()
    if len(p) >= 3:
        ino, st, pa = p[0], p[1], p[2]
        iname[ino] = st
        ipath[ino] = pa
targets = ["/var/run/pwhm_usp.sock", "/var/run/ubus/ubus.sock", "/tmp/beerocks/uds_broker"]
print("\n== [1] who LISTENS vs CONNECTS on the 3 target sockets (single scan) ==")
for t in targets:
    # find all pids that hold an fd whose socket inode maps to path t
    out = R("for p in " + " ".join(amx+wld+gl+i19+pids('ubusd')) + "; do "
             "for fd in /proc/$p/fd/*; do l=$(readlink \"$fd\" 2>/dev/null); "
             "ino=${l#socket:}; ino=${ino%\\]; "
             "grep -aq \"$ino * $t\" /proc/net/unix 2>/dev/null && echo \"pid $p holds $t\"; done; done", t=60)[0]
    print("### %s =>" % t, out.strip() or "(no GL proc holds it)")

print("\n== [2] per-GL-process fd -> socket path resolution ==")
for label, p in (("amxrt",amx[0] if amx else None), ("wld",wld[0] if wld else None),
                 ("gl",gl[0] if gl else None), ("i19",i19[0] if i19 else None)):
    if not p: 
        print("%s: (none)" % label); continue
    out = R("for fd in /proc/%s/fd/*; do l=$(readlink \"$fd\" 2>/dev/null); case \"$l\" in socket:*) echo \"$fd ${l#socket:}\\]\";; esac; done" % p, t=40)[0]
    print("\n--- %s (%s) ---" % (label, p))
    for ln in out.splitlines():
        toks = ln.split()
        if len(toks) >= 2:
            ino = toks[1]
            print("   fd%-4s -> %s  state=%s" % (ino, ipath.get(ino, "?"), iname.get(ino, "?")))
    # fallback: show raw too
    if not out.strip():
        print("   (no socket fds resolved; raw):", R("ls -l /proc/%s/fd 2>/dev/null | grep -ac socket" % p, t=25)[0].strip())

print("\n== [3] DM-link verdict helper ==")
print("Does amxrt hold pwhm_usp.sock (LISTEN/CONNECTED)?  ", 
      R("ls -l /proc/%s/fd 2>/dev/null | grep -ac pwhm_usp" % (amx[0] if amx else "0"), t=25)[0].strip())
print("Does WLD hold pwhm_usp.sock?  ",
      R("ls -l /proc/%s/fd 2>/dev/null | grep -ac pwhm_usp" % (wld[0] if wld else "0"), t=25)[0].strip())
print("Does gl-mesh hold pwhm_usp.sock?  ",
      R("ls -l /proc/%s/fd 2>/dev/null | grep -ac pwhm_usp" % (gl[0] if gl else "0"), t=25)[0].strip())

print("\n== [4] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-SOCKMAP (every vessel's two ends named; the one missing end = the single bridge to fix)")
b.close()

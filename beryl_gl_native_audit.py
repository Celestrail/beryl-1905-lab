"""NATIVE AUDIT: is the open base's OWN GL mesh stack the right engine? (route-required-to-existing)
READ-only + process ground truth. 195 stays L2-blocked. Beryl calm.
[0] process truth (i1905d/gl-mesh/amxrt/devinfo) + load
[1] /etc/init.d/gl-mesh.openbak FULL (open base's own mesh service definition - who starts what, in what order, with which ODLs)
[2] native GL lua tree under /usr/local/lib/lua/5.4/gl (wld? i1905? mesh entries? backends?) vs island
[3] native C binaries: which /usr/bin|/usr/sbin|/usr/local files are REAL (open-base) vs my island symlinks
[4] AMX wire names: strings 05-mod-amxb-ubus.so + amxrt + amx-cli (hub object/socket/env) + /proc fd of live amxrt
[5] did I clobber native entries? check .bak/.orig + any open-base gl-mesh/i1905d/wld under /usr (size/type)
[6] PC: do we have the open-base firmware image / backup tar to restore clobbered native files? (list candidates)
[7] crash guard + health"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
I = "/opt/mtkmesh/island"
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")

def run(c, t=200, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(6)

print("== [0] process truth ==")
print(run("ps | grep -aE 'boot_i1905d|boot_glmesh|amxrt|amx-cli|eco /opt' | grep -av grep | head -10; cat /proc/loadavg", t=40)[:700])

print("\n== [1] OPEN-BASE gl-mesh init (the authoritative native startup) ==")
print(run("ls -la /etc/init.d/ | grep -aiE 'gl|amx|mesh|prpl|wld|i1905' ; echo; echo =====; cat /etc/init.d/gl-mesh.openbak 2>/dev/null | head -120", t=40)[:3500])
print("other openbak/orig services:", run("ls /etc/init.d/ | grep -aiE 'bak|orig' | tr '\\n' ' '; echo", t=30)[:200])

print("\n== [2] NATIVE GL lua tree (open base, not island) ==")
print("native /usr/local/lib/lua/5.4/gl tree:", run("find /usr/local/lib/lua/5.4/gl -maxdepth 2 2>/dev/null | head -50", t=40)[:1500])
print("native gl/mesh entries?", run("ls -la /usr/local/lib/lua/5.4/gl/mesh/ 2>/dev/null | head -30; echo --i1905/wld/mesh entries under native gl--; "
      "find /usr/local/lib/lua/5.4/gl -maxdepth 3 \\( -name 'wld*' -o -name 'i1905*' -o -name 'mesh*' -o -name 'core*' \\) 2>/dev/null | head -20", t=40)[:1800])
print("native sbin entries (i1905d/gl-mesh/wld real?):",
      run("for f in /usr/sbin/i1905d /usr/sbin/gl-mesh /usr/sbin/wld /usr/sbin/dms /usr/bin/wld /usr/bin/dms; do "
          "if [ -e $f ]; then printf '%s: ' $f; if [ -L $f ]; then echo SYMLINK->$(readlink $f); elif [ -s $f ]; then echo REAL-$(wc -c <$f)B; else echo EMPTY; fi; else echo \"$f: absent\"; fi; done", t=40)[:900])

print("\n== [3] which amx binaries are REAL open-base files ==")
print(run("for f in /usr/bin/amxrt /usr/bin/amx-cli /usr/bin/mods/amxb/05-mod-amxb-ubus.so /usr/bin/mods/usp/mod-amxb-usp.so; do "
          "printf '%s: ' $f; if [ -L $f ]; then echo SYMLINK->$(readlink $f); elif [ -s $f ]; then echo REAL-$(wc -c<$f)B; else echo absent; fi; done; "
          "echo --real-amx-anywhere--; find /usr -maxdepth 4 -type f \\( -name 'amxrt' -o -name 'amx-cli' -o -name 'amx' \\) 2>/dev/null | head", t=40)[:800])

print("\n== [4] AMX hub object/socket names (strings) + live amxrt fds ==")
print("amxb-ubus module strings:", run("strings /usr/bin/mods/amxb/05-mod-amxb-ubus.so 2>/dev/null | grep -aiE 'ubus|/var/run|/tmp/|amx|dm|socket|\\.sock' | sort -u | head -20", t=40)[:900])
print("amxrt strings (env/sockets):", run("strings %s/usr/bin/amxrt 2>/dev/null | grep -aE '^AMX_|/var/run|/tmp/|/dev/shm|ubus|\\.sock' | sort -u | head -15" % I, t=40)[:600])
amxpid = run("ps | grep -a 'amxrt' | grep -av grep | awk '{print $1}' | head -1", t=30)
print("live amxrt pid:", amxpid, "-> fds:", run("ls -l /proc/%s/fd 2>/dev/null | grep -aiE 'socket|unix' | head -10" % (amxpid or "1"), t=30)[:500])
print("all unix sockets (AMX-related):", run("cat /proc/net/unix 2>/dev/null | grep -aiE 'amx|dm|wld|prpl|beerocks' | head -12 || echo none", t=30)[:600])

print("\n== [5] clobber check: any .bak/.orig of native entries + open-base mesh service name ==")
print(run("find /usr/sbin /usr/bin /etc/init.d -maxdepth 1 \\( -name '*.bak' -o -name '*.orig' -o -name '*.openbak' \\) 2>/dev/null | head -15; "
          "echo --procd-services-with-amx--; grep -rlE 'amxrt|wld.lua|device-info.odl' /etc/init.d/ 2>/dev/null | head", t=40)[:700])

print("\n== [6] PC candidates for open-base firmware/backup (restore clobbered natives if needed) ==")
print(run("echo (run this on PC, not Beryl)"))  # placeholder; do PC-side in shell after

print("\n== [7] crash guard + health ==")
print("bad-arg:", run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=30) or "0",
      "| gl_195block:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo MISSING", t=30)[:50])
print(run("cat /proc/loadavg; free | head -2 | cut -c1-56", t=30)[:200])
print("\nDONE-NATIVE-AUDIT (if native tree + .openbak cover i1905d+gl-mesh+wld+AMX-DM-native -> switch engine to NATIVE (restore clobbered natives, run open-base init), retire island; else the exact missing hub binary is named)")


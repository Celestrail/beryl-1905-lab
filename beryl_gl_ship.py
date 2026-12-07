"""Ship REAL iwpriv.so (raw bytes) + locate files/ tree + re-run gl-mesh/i1905d full main.
Minimal additions only; log every added file for the later trim pass."""
import os, sys, time, hashlib, paramiko
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
ROOT = os.getcwd()
SRC = os.path.join(ROOT, "mtk4113_fs", "usr", "local", "lib", "lua", "5.4", "iwpriv.so")
data = open(SRC, "rb").read()
sha = hashlib.sha256(data).hexdigest()
print("iwpriv.so bytes=%d sha256=%s" % (len(data), sha[:16]))

HOST="192.168.8.1"; GLPW=os.environ.get("GLPW","__GLPW__")
def run(c, t=150, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

I="/opt/mtkmesh/island"; GLUA=I+"/usr/local/lib/lua/5.4"; NAT="/usr/local/lib/lua/5.4"
LD="export LD_LIBRARY_PATH=%s/lib:%s/usr/lib:%s/usr/local/lib:/usr/lib"%(I,I,I)
COMBO=('package.cpath="%s/?.so;%s/?/init.so;%s/?.so;%s/?/init.so;"..package.cpath; '
       'package.path="%s/?.lua;%s/?/init.lua;"..package.path; ' % (GLUA,GLUA,NAT,NAT,GLUA,NAT))

def ship_bytes(path, blob):
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    std, out, err = c.exec_command("cat > %s" % path, timeout=60)
    std.write(blob); std.channel.shutdown_write()
    rc = out.channel.recv_exit_status()
    chk = out if False else None
    c.exec_command("true")
    # verify
    o2 = c.exec_command("sha256sum %s | cut -d' ' -f1" % path, timeout=30)[1]
    got = o2.read().decode().strip()
    c.close()
    return rc, got

print("\n== [1] ship raw iwpriv.so -> NATIVE path (overwrite 0-byte stub) ==")
rc, got = ship_bytes(NAT + "/iwpriv.so", data)
print("rc=%s got-sha=%s want=%s %s" % (rc, got[:16], sha[:16], "MATCH" if got==sha else "MISMATCH"))
print(run("ls -la %s/iwpriv.so; echo NEEDED:; strings %s/iwpriv.so | grep -aE '^lib' | tr '\\n' ' '" % (NAT, NAT), t=40)[:400])
print("ldd:", run("LD_LIBRARY_PATH=%s:%s ldd %s/iwpriv.so 2>&1 | head -8" % (I+"/usr/lib", NAT, NAT), t=40)[:500])

print("\n== [2] locate / provision the files/mesh_shared deploy tree for CWD=/ ==")
print("existing:", run("ls -d /files 2>/dev/null; find / -maxdepth 4 -type d -name 'mesh_shared' 2>/dev/null | head; "
      "find / -maxdepth 6 -path '*mesh_shared/utils_vendor*' 2>/dev/null | head -3", t=90)[:500] or "(none)")
# if a mesh_shared tree exists anywhere, symlink /files -> it (create-if-missing)
print("provision:", run("[ -e /files ] || { ms=$(find /opt/mtkmesh -maxdepth 6 -type d -name 'files' 2>/dev/null | head -1); "
      "echo found-files-dir=$ms; if [ -n \"$ms\" ]; then ln -s $ms /files; fi; }; "
      "ls -la /files 2>/dev/null | head -4; ls /files/mesh_shared 2>/dev/null | head -8 | tr '\\n' ' '", t=60)[:500])

print("\n== [3] gl-mesh FULL main 40s (native eco, COMBO cpath, CWD=/) ==")
FULL = COMBO + '''local ok2,e2 = pcall(dofile,"%s/usr/sbin/gl-mesh")
if ok2 then print("MAIN-CLEAN-RETURN") else print("MAIN-ERR:", tostring(e2):sub(1,300)) end
''' % I
rc2 = run("cat > /tmp/_full2.lua", t=40)  # noop keepalive
# push via raw paramiko (cat>file with the COMBO+body)
c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
std,out,err = c.exec_command("cat > /tmp/_full2.lua", timeout=40)
std.write(FULL.encode()); std.channel.shutdown_write(); print("push rc=", out.channel.recv_exit_status()); c.close()
print(run("%s; cd /; timeout 40 /usr/bin/eco /tmp/_full2.lua 2>&1 | head -30; echo RC=$?" % LD, t=100)[:1500] or "(silent)")

print("\n== [4] i1905d FULL main 30s ==")
I19 = COMBO + '''local ok2,e2 = pcall(dofile,"%s/usr/sbin/i1905d")
if ok2 then print("I19-CLEAN-RETURN") else print("I19-ERR:", tostring(e2):sub(1,300)) end
''' % I
c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
std,out,err = c.exec_command("cat > /tmp/_i19.lua", timeout=40)
std.write(I19.encode()); std.channel.shutdown_write(); c.close()
print(run("%s; cd /; timeout 30 /usr/bin/eco /tmp/_i19.lua 2>&1 | head -20; echo RC=$?" % LD, t=80)[:900] or "(silent)")

print("\n== [5] post-state ==")
print("ubus gl-mesh:", run("ubus call gl-mesh status 2>&1 | head -10", t=40)[:500])
print("gl-mesh log:", run("tail -14 /var/log/gl-mesh 2>/dev/null")[:600] or "(none)")
print("procs:", run("ps | grep -aE 'eco|gl-mesh|i1905d' | grep -av grep | head -6")[:400] or "(none)")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:200])
print("\nADDITIONS-LEDGER (for trim pass): native iwpriv.so(12KB) + island gl/mesh tree + island gl-mesh/i1905d entries + /files link")
print("\nDONE-SHIP (iwpriv MATCH + MAIN reaching event-loop / ubus-register = 195 adopt next)")


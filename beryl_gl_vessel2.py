"""beryl_gl_vessel2.py - READ-ONLY. Correct inode->path,state join. For each GL process, resolve
every socket fd to (path, state) and explicitly count CONNECTED clients on pwhm_usp.sock.
State: 0001=LISTEN 0003=CONNECTED 0000=UNCONNECTED. No restarts, no writes.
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

SCRIPT = r"""#!/bin/sh
# inode state path
awk 'NR>1 && $6!="0" { print $6" "$5" "$7 }' /proc/net/unix > /tmp/umap.txt
lookup() { awk -v i="$1" '$1==i {printf "%s|%s", $2, $3; exit}' /tmp/umap.txt; }
show() {
  p="$1"; lbl="$2"
  echo "=== $lbl (pid $p) ==="
  for fd in /proc/$p/fd/*; do
    l=$(readlink "$fd" 2>/dev/null)
    case "$l" in
      socket:\[*\]) ino=${l#socket:\[}; ino=${ino%]}; r=$(lookup "$ino"); echo "  fd=${fd##*/} ino=$ino state=${r%%|*} path=${r#*|}" ;;
    esac
  done
}
show "$1" "amxrt"; show "$2" "wld"; show "$3" "gl-mesh"; show "$4" "i1905d"
echo "=== CONNECTED pwhm_usp clients (raw) ==="
grep -a pwhm_usp /proc/net/unix
echo "=== CONNECTED ubus.sock clients count ==="
awk 'NR>1 && $5=="0003" && $7 ~ /ubus.sock/ {c++} END{print c+0}' /proc/net/unix
"""
print("== [0] guard + pids ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=40)[0])
amx = pids("island/usr/bin/amxrt"); wld = pids("boot_wld"); gl = pids("boot_glmesh"); i19 = pids("boot_i1905d")
plist = [str(x[0]) if x else "0" for x in (amx, wld, gl, i19)]
print("amxrt/wld/gl/i19:", *plist)

c = b.client if b.client else b.connect()
s, o, e = c.exec_command("cat > /tmp/vessel2.sh", timeout=40)
s.write(SCRIPT.encode()); s.flush(); s.channel.shutdown_write()
print("\n== [1] corrected per-process socket map ==")
print(R("sh /tmp/vessel2.sh " + " ".join(plist), t=90)[0])

print("\n== [2] gl-mesh DM-GET log lines (query EndPoint/Initialized completed vs failed) ==")
print(R("grep -a 'WLD-SYNC\\|query EndPoint\\|query initialized\\|empty response\\|AMX backend' /var/log/gl-mesh | tail -12", t=40)[0])

print("\n== [3] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-VESSEL2 (connected-pwhm count>0 = bridge alive; =0 + gl 'AMX backend load' err = missing USP client connect)")
b.close()

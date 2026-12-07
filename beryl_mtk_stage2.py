"""STAGE 2 (on Beryl): harvest MTK 4.11.3 mesh stack into a transplant set.
[1] PC http :8000 -> Beryl curl /tmp/mtk4113.tar (83MB) + verify size 83446814
[2] Beryl: untar; insmod loop+squashfs; mount -o loop root -> /mnt/mtk
[3] opkg world scan: seed pkgs matching prpl/beerock/i1905/onf/gl-sdk5-mesh/amx/libprplware;
    Depends closure from .control; file lists from .list; copy files (path-preserved) to /tmp/transplant/files
[4] build /tmp/transplant.tar.gz + print manifest summary (pkg list, file count, bytes, key dirs)
Read-only on Beryl's running system (work entirely in /tmp + /mnt)."""
import os, sys, time, socket, subprocess
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
TAR = "mt3000-4.11.3_release2-1226-1127-1795751148.tar"
FULL = 83446814

def q(c, t=120, retry=2):
    for a in range(retry+1):
        try:
            b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL: %s" % str(ex)[:45]
            time.sleep(6)

# PC http server
try:
    s = socket.create_connection(("127.0.0.1",8000),2); s.close()
except Exception:
    subprocess.Popen([sys.executable,"-m","http.server","8000"], cwd=os.getcwd(),
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(2)
P = None
try:
    P = subprocess.check_output(["powershell","-NoProfile","-Command",
        "Get-NetIPAddress -InterfaceAlias 'Ethernet 4' -AddressFamily IPv4 | "
        "Where-Object {$_.IPAddress -like '192.168.8.*'} | Select-Object -First 1 -ExpandProperty IPAddress"],
        text=True, timeout=15).strip()
except Exception: pass
print("PC 8.x IP:", P or "(none - abort)")
if not P: sys.exit(1)

print("== [1] transfer MTK tar to Beryl ==")
print(q("rm -f /tmp/mtk4113.tar; curl -s -o /tmp/mtk4113.tar http://%s:8000/%s; echo rc=$?; wc -c < /tmp/mtk4113.tar" % (P, TAR), t=400)[:160])
if q("wc -c < /tmp/mtk4113.tar 2>/dev/null").strip() != str(FULL):
    print("size mismatch - retry"); time.sleep(5)
    print(q("curl -s -o /tmp/mtk4113.tar http://%s:8000/%s; wc -c < /tmp/mtk4113.tar" % (P, TAR), t=400)[:120])
    if q("wc -c < /tmp/mtk4113.tar").strip() != str(FULL):
        print("transfer FAILED - abort"); sys.exit(1)
print("tar OK (%d bytes)" % FULL)

print("\n== [2] untar + loop-mount squashfs root ==")
print(q("rm -rf /tmp/mtkfs; mkdir -p /tmp/mtkfs; tar xf /tmp/mtk4113.tar -C /tmp/mtkfs 2>&1 | head -3; "
        "ls /tmp/mtkfs/sysupgrade-glinet_gl-mt3000/ 2>/dev/null", t=180)[:200])
print(q("modprobe loop 2>/dev/null; modprobe squashfs 2>/dev/null; lsmod | grep -aE 'loop|squashfs'; "
        "mkdir -p /mnt/mtk; mount -t squashfs -o ro,loop /tmp/mtkfs/sysupgrade-glinet_gl-mt3000/root /mnt/mtk 2>&1; "
        "ls /mnt/mtk | head -8", t=120)[:300])
if "CONNFAIL" in q("ls /mnt/mtk 2>&1 | head -1"):
    time.sleep(10)
print("mounted?", q("mount | grep -a 'mtk' | head -2") or "(NOT mounted - check /tmp/mtkfs path; abort next step)")
if "mtk" not in (q("mount | grep -a mtk") or ""):
    print("mount failed - abort"); sys.exit(1)

print("\n== [3] opkg world scan + closure + harvest ==")
HARVEST = r'''
FS=/mnt/mtk; O=$FS/usr/lib/opkg/info; T=/tmp/transplant
rm -rf $T; mkdir -p $T/files
# seed pkgs
pkgs=$(cd $O && ls *.list 2>/dev/null | sed s/.list//)
seed=$(echo "$pkgs" | grep -aiE 'prplmesh|beerock|i1905d|onf|gl-sdk5-mesh|^amx|libamx|libprplware|^prpl' | tr '\n' ' ')
echo "SEED: $seed"
# closure via Depends
closure="$seed"
prev=""
while [ "$closure" != "$prev" ]; do
  prev="$closure"
  for p in $closure; do
    deps=$(sed -n 's/^Depends: //p' $O/$p.control 2>/dev/null | tr ',' '\n' | sed 's/(.*//;s/^ *//' | grep -ax "$pkgs" 2>/dev/null)
    for d in $deps; do echo "$closure" | grep -qx "$d" || closure="$closure $d"; done
  done
done
echo "$closure" | tr ' ' '\n' | sort -u | sed '/^$/d' > $T/pkgs.txt
echo "CLOSURE COUNT: $(wc -l < $T/pkgs.txt)"
# file lists
: > $T/files.txt
for p in $(cat $T/pkgs.txt); do
  if [ -f $O/$p.list ]; then sed 's|^/||' $O/$p.list >> $T/files.txt; fi
done
sort -u $T/files.txt | sed '/^$/d' > $T/files.sorted
echo "FILES: $(wc -l < $T/files.sorted)"
# copy real files
cd $FS; copied=0; bytes=0
while read -r f; do
  if [ -f "$f" ]; then mkdir -p $T/files/$(dirname $f); cp -p $f $T/files/$f; copied=$((copied+1)); bytes=$((bytes+$(wc -c < $f))); fi
done < $T/files.sorted
echo "COPIED: $copied bytes=$bytes"
# key layout report
echo "--- key files ---"
for k in usr/sbin/i1905d usr/sbin/gl-mesh opt/prplmesh usr/bin/prplmesh_cli usr/bin/eco usr/bin/amxrt etc/init.d; do
  n=$(grep -ac "^$k" $T/files.sorted 2>/dev/null || echo 0); echo "$k: $n files"
done
grep -aiE '^opt/prplmesh|^usr/sbin/(i1905|gl-mesh)|^usr/bin/(prpl|amx|eco)' $T/files.sorted | head -30
'''
open("/tmp/_harvest.sh","w").write(HARVEST)
# push script via raw cat over exec channel
b = BerylSSH(); b.connect()
ch = b.client.exec_command("cat > /tmp/_harvest.sh")
ch.sendall(HARVEST.encode()); ch.shutdown_write(); ch.close()
rc,o,e = b.run("sh /tmp/_harvest.sh 2>&1 | tail -60", t=600); b.close()
print(o[-3000:] if o.strip() else "(no output) " + e[:200])

print("\n== [4] stage tarball ==")
print(q("cd /tmp && tar czf /tmp/transplant.tar.gz -C /tmp/transplant pkgs.txt files.sorted files 2>&1 | head -2; "
        "wc -c /tmp/transplant.tar.gz 2>/dev/null; md5sum /tmp/transplant.tar.gz 2>/dev/null", t=300)[:200])
print("umount /mnt/mtk; DONE-STAGE2 (next: push transplant onto /usr via tar -xz with --keep-old-files into running root? no -> /overlay/upper for persistence)")

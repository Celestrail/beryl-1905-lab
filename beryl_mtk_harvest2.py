"""STAGE 2b (resilient, single-pass, background): full MTK-tar harvest on Beryl.
[1] ensure PC http :8000; transfer MTK tar -> /tmp/mtk4113.tar (retry to exact size)
[2] modprobe loop+squashfs; mount -o ro,loop root -> /mnt/mtk
[3] opkg world scan: seed mesh pkgs -> Depends closure -> .list files -> copy to /tmp/transplant/files
[4] stage /tmp/transplant.tar.gz; print manifest (pkgs, file count, key dirs, bytes)
All steps reconnect-safe (fresh SSH per q()); idempotent (rebuilds /tmp state).
NO change to Beryl's running system - harvest is /tmp + /mnt only."""
import os, sys, time, socket, subprocess
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

TAR = "mt3000-4.11.3_release2-1226-1127-1795751148.tar"
FULL = 83446814

def q(c, t=120, retry=3, wait=8):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close()
            return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL: %s" % str(ex)[:50]
            time.sleep(wait)

def pc_ip():
    try:
        return subprocess.check_output(["powershell", "-NoProfile", "-Command",
            "Get-NetIPAddress -InterfaceAlias 'Ethernet 4' -AddressFamily IPv4 | "
            "Where-Object {$_.IPAddress -like '192.168.8.*'} | Select-Object -First 1 -ExpandProperty IPAddress"],
            text=True, timeout=15).strip()
    except Exception: return ""

def step(label, out):
    print("[%s] %s" % (label, (out or "").splitlines()[0][:150] if out and not out.startswith("CONNFAIL") else "CONNFAIL"), flush=True)

# ---- PC http ----
try:
    s = socket.create_connection(("127.0.0.1", 8000), 2); s.close()
except Exception:
    subprocess.Popen([sys.executable, "-m", "http.server", "8000"], cwd=os.getcwd(),
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(2)
P = pc_ip()
print("PC 8.x:", P, "| starting harvest", flush=True)
if not P:
    print("NO PC IP - abort"); sys.exit(1)

# ---- [1] transfer ----
ok = False
for attempt in range(3):
    sz = q("rm -f /tmp/mtk4113.tar; curl -s -o /tmp/mtk4113.tar http://%s:8000/%s; wc -c < /tmp/mtk4113.tar 2>/dev/null" % (P, TAR), t=420)
    if sz.strip() == str(FULL):
        ok = True; break
    print("transfer attempt %d: %s" % (attempt + 1, sz[:80]), flush=True)
    time.sleep(10)
if not ok:
    print("TRANSFER FAILED - abort"); sys.exit(1)
print("== [1] tar transferred (%d bytes) ==" % FULL, flush=True)

# ---- [2] mount ----
step("modprobe", q("modprobe loop 2>/dev/null; modprobe squashfs 2>/dev/null; lsmod | grep -aE 'loop|squashfs' | wc -l", t=60))
step("untar", q("rm -rf /tmp/mtkfs; mkdir -p /tmp/mtkfs; tar xf /tmp/mtk4113.tar -C /tmp/mtkfs 2>&1 | head -2; ls /tmp/mtkfs/sysupgrade-glinet_gl-mt3000/", t=240))
step("mount", q("umount /mnt/mtk 2>/dev/null; mkdir -p /mnt/mtk; mount -t squashfs -o ro,loop /tmp/mtkfs/sysupgrade-glinet_gl-mt3000/root /mnt/mtk 2>&1; mount | grep -ac mtk", t=120))
if "CONNFAIL" in q("ls /mnt/mtk | head -1", t=40) or "mtk" not in (q("mount | grep -a mtk") or ""):
    print("MOUNT FAILED - abort"); sys.exit(1)
print("== [2] MTK root mounted ==" , flush=True)

# ---- [3] harvest script ----
HARVEST = r'''
FS=/mnt/mtk; O=$FS/usr/lib/opkg/info; T=/tmp/transplant
rm -rf $T; mkdir -p $T/files
pkgs=$(cd $O && ls *.list 2>/dev/null | sed s/.list// | tr '\n' ' ')
echo "opkg info entries: $(cd $O && ls *.list 2>/dev/null | wc -l)"
seed=$(echo "$pkgs" | grep -aiE 'prplmesh|beerock|i1905d|onf|gl-sdk5-mesh|gl-sdk4-mesh|amx|libprplware|^prpl' | tr '\n' ' ')
echo "SEED: $seed"
closure="$seed"; prev=""; i=0
while [ "$closure" != "$prev" ] && [ $i -lt 6 ]; do
  i=$((i+1)); prev="$closure"
  for p in $closure; do
    deps=$(sed -n 's/^Depends: //p' $O/$p.control 2>/dev/null | tr ',' '\n' | sed 's/(.*//;s/^ *//' | grep -ax -e "$pkgs" 2>/dev/null)
    for d in $deps; do echo "$closure" | grep -qx "$d" || closure="$closure $d"; done
  done
done
echo "$closure" | tr ' ' '\n' | sort -u | sed '/^$/d' > $T/pkgs.txt
echo "CLOSURE: $(wc -l < $T/pkgs.txt) pkgs"
cat $T/pkgs.txt
: > $T/files.txt
for p in $(cat $T/pkgs.txt); do [ -f $O/$p.list ] && sed 's|^/||' $O/$p.list >> $T/files.txt; done
sort -u $T/files.txt | sed '/^$/d' > $T/files.sorted
echo "FILES: $(wc -l < $T/files.sorted)"
cd $FS; copied=0; bytes=0
while read -r f; do
  if [ -f "$f" ]; then mkdir -p $T/files/$(dirname $f); cp -p $f $T/files/$f; copied=$((copied+1)); bytes=$((bytes+$(wc -c < $f))); fi
done < $T/files.sorted
echo "COPIED: $copied bytes=$bytes"
echo "--- key presence ---"
for k in usr/sbin/i1905d usr/sbin/gl-mesh opt/prplmesh usr/bin/prplmesh_cli usr/bin/eco usr/bin/amxrt usr/bin/amx-cli etc/init.d usr/local/lib/lua; do
  echo "$k: $(grep -ac "^$k" $T/files.sorted 2>/dev/null)"
done
grep -aiE '^opt/prplmesh/|^usr/sbin/(i1905d|gl-mesh)|^usr/bin/(prpl|amx|eco)|^etc/init.d/(prpl|i1905|gl-mesh)|^etc/config/prpl|^etc/amx' $T/files.sorted | head -40
'''
b = BerylSSH(); b.connect()
stdin, stdout, stderr = b.client.exec_command("cat > /tmp/_harvest.sh", timeout=60)
stdin.sendall(HARVEST.encode()); stdin.flush(); stdin.channel.shutdown_write()
stdout.read()
rc, o, e = b.run("sh /tmp/_harvest.sh 2>&1", t=900); b.close()
harv = o.strip()
print("== [3] harvest ==" , flush=True)
print(harv[-3500:] if harv else "(no output) " + e[:200], flush=True)
if "COPIED:" not in harv:
    print("HARVEST INCOMPLETE - will still try to stage what exists"); flush = None

# ---- [4] stage tarball ----
st = q("cd /tmp && tar czf /tmp/transplant.tar.gz -C /tmp/transplant pkgs.txt files.sorted files 2>/dev/null; wc -c /tmp/transplant.tar.gz; md5sum /tmp/transplant.tar.gz", t=300)
print("\n== [4] staged ==" , flush=True)
print(st[:200], flush=True)
print("DONE-STAGE2B (mount stays live; next: overlay-install onto running root + i1905d/prplmesh bring-up + 195 adopt)", flush=True)

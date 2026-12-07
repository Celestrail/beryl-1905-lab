"""Continue stage2 harvest on Beryl (MTK root already loop-mounted at /mnt/mtk).
opkg world scan + Depends closure + file harvest into /tmp/transplant, then stage tarball."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def q(c, t=120, retry=2):
    for a in range(retry+1):
        try:
            b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL: %s" % str(ex)[:45]
            time.sleep(6)

HARVEST = r'''
FS=/mnt/mtk; O=$FS/usr/lib/opkg/info; T=/tmp/transplant
echo "=== [0] mount still live? ==="
mount | grep -a mtk || { echo "MOUNT GONE - abort"; exit 1; }
ls $O 2>/dev/null | wc -l
rm -rf $T; mkdir -p $T/files
pkgs=$(cd $O && ls *.list 2>/dev/null | sed s/.list// | tr '\n' ' ')
seed=$(echo "$pkgs" | grep -aiE 'prplmesh|beerock|i1905d|onf|gl-sdk5-mesh|gl-sdk4-mesh|amx|libprplware|^prpl' | tr '\n' ' ')
echo "SEED: $seed"
closure="$seed"; prev=""
i=0
while [ "$closure" != "$prev" ] && [ $i -lt 6 ]; do
  i=$((i+1)); prev="$closure"
  for p in $closure; do
    deps=$(sed -n 's/^Depends: //p' $O/$p.control 2>/dev/null | tr ',' '\n' | sed 's/(.*//;s/^ *//' | grep -ax -e "$pkgs" 2>/dev/null)
    for d in $deps; do echo "$closure" | grep -qx "$d" || closure="$closure $d"; done
  done
done
echo "$closure" | tr ' ' '\n' | sort -u | sed '/^$/d' > $T/pkgs.txt
echo "CLOSURE: $(wc -l < $T/pkgs.txt) pkgs"; cat $T/pkgs.txt
: > $T/files.txt
for p in $(cat $T/pkgs.txt); do
  [ -f $O/$p.list ] && sed 's|^/||' $O/$p.list >> $T/files.txt
done
sort -u $T/files.txt | sed '/^$/d' > $T/files.sorted
echo "FILES: $(wc -l < $T/files.sorted)"
cd $FS; copied=0; bytes=0
while read -r f; do
  if [ -f "$f" ]; then mkdir -p $T/files/$(dirname $f); cp -p $f $T/files/$f; copied=$((copied+1)); bytes=$((bytes+$(wc -c < $f))); fi
done < $T/files.sorted
echo "COPIED: $copied bytes=$bytes"
echo "--- key presence ---"
for k in usr/sbin/i1905d usr/sbin/gl-mesh opt/prplmesh usr/bin/prplmesh_cli usr/bin/eco usr/bin/amxrt usr/bin/amx-cli etc/init.d; do
  echo "$k: $(grep -ac "^$k" $T/files.sorted 2>/dev/null)"
done
grep -aiE '^opt/prplmesh/|^usr/sbin/(i1905d|gl-mesh)|^usr/bin/(prpl|amx|eco)|^etc/init.d/(prpl|i1905|gl-mesh|gl-sdk5)|^etc/config/prpl|^etc/amx' $T/files.sorted | head -40
'''
# push via raw cat over exec (no /tmp on Windows)
b = BerylSSH(); b.connect()
ch = b.client.exec_command("cat > /tmp/_harvest.sh")
ch.sendall(HARVEST.encode()); ch.shutdown_write(); ch.close()
rc,o,e = b.run("sh /tmp/_harvest.sh 2>&1", t=900); b.close()
print(o[-4000:] if o.strip() else "(no output) " + e[:300])

print("\n== [4] stage tarball ==")
print(q("tar czf /tmp/transplant.tar.gz -C /tmp/transplant pkgs.txt files.sorted files 2>/dev/null; wc -c /tmp/transplant.tar.gz; md5sum /tmp/transplant.tar.gz", t=300)[:160])

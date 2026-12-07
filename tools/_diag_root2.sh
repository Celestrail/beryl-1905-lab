#!/system/bin/sh
echo "== processes touching ethernet/pc-link =="
ps -A 2>/dev/null | grep -iE "eth|samba|pcd" | grep -v grep
echo "== ethernet-pc-link.log tail =="
tail -n 12 /data/local/tmp/ethernet-pc-link.log
echo "== service.d scripts =="
ls -la /data/adb/service.d/
echo "== who references 10.253.94 =="
grep -rl "10\.253\.94" /data/adb/service.d/ /data/adb/post-fs-data.d/ /data/adb/modules/ 2>/dev/null
echo "== module scripts referencing pc0 =="
grep -rl "pc0" /data/adb/service.d/ /data/adb/post-fs-data.d/ /data/adb/modules/ 2>/dev/null
echo "== pc0 addr/rules now =="
ip -4 -o addr show dev pc0
ip rule | grep -E "31000|12000"

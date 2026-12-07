#!/system/bin/sh
# Move backup scripts OUT of service.d (Magisk executes everything in it),
# then start exactly one v3 loop and verify the state stays clean.
mkdir -p /data/adb/service.d-backups
mv -f /data/adb/service.d/ethernet-pc-link.sh.bak-20261015 /data/adb/service.d-backups/ 2>/dev/null
mv -f /data/adb/service.d/ethernet-pc-link.sh.bak-20261106 /data/adb/service.d-backups/ 2>/dev/null
echo "== service.d now =="
ls -la /data/adb/service.d/
nohup /data/adb/service.d/ethernet-pc-link.sh >/dev/null 2>&1 &
sleep 10
echo "== snapshot 1 =="
ip -4 -o addr show dev pc0
ip route | grep default
ip rule | grep -E "31000|12000"
sleep 7
echo "== snapshot 2 (7s later) =="
ip -4 -o addr show dev pc0
ip rule | grep -E "31000|12000"

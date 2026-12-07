#!/system/bin/sh
# Swap running loop to v3 (wifi-shared-IP) and clean current state
pids=$(ps -A 2>/dev/null | grep -E "/data/adb/service.d/ethernet-pc-link" | grep -v grep | awk '{print $2}')
if [ -n "$pids" ]; then kill $pids 2>/dev/null; echo "killed old loops: $pids"; fi
cp /data/local/tmp/_eth_boot_v3.sh /data/adb/service.d/ethernet-pc-link.sh
chmod 755 /data/adb/service.d/ethernet-pc-link.sh
nohup /data/adb/service.d/ethernet-pc-link.sh >/dev/null 2>&1 &
sleep 8
echo "== pc0 now =="
ip -4 -o addr show dev pc0
ip route | grep default
ip rule | grep -E "31000|12000"
echo "== installed =="
head -n 6 /data/adb/service.d/ethernet-pc-link.sh

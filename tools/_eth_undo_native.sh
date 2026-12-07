#!/system/bin/sh
# Undo the pc0 rename hack: disable our boot script and restore eth0 so the
# native Samsung Ethernet option (Settings > More connection settings) returns.
log() { echo "[undo] $1"; }
# 1) kill every ethernet-pc-link loop
for c in /proc/[0-9]*/cmdline; do
  if tr '\0' ' ' < "$c" 2>/dev/null | grep -q "ethernet-pc-link.sh"; then
    pid=$(echo "$c" | cut -d/ -f3)
    kill "$pid" 2>/dev/null && log "killed loop $pid"
  fi
done
# 2) move our script out of service.d so Magisk never runs it again
if [ -f /data/adb/service.d/ethernet-pc-link.sh ]; then
  mv -f /data/adb/service.d/ethernet-pc-link.sh /data/adb/service.d-backups/ethernet-pc-link.sh.disabled-20261106
  log "moved script to service.d-backups (disabled)"
fi
# 3) rename pc0 back to eth so Android EthernetService can see it
if ip link show pc0 >/dev/null 2>&1 && ! ip link show eth0 >/dev/null 2>&1; then
  ip link set pc0 down
  ip link set pc0 name eth0
  ip link set eth0 up
  log "renamed pc0 back to eth0"
fi
# 4) drop our manual addresses/routes/rules so nothing conflicts
ip -4 addr del 192.168.8.181/24 dev eth0 2>/dev/null && log "removed manual 192.168.8.181 from eth0"
ip -4 addr del 10.253.94.2/30 dev eth0 2>/dev/null && log "removed stale /30"
ip -4 addr del 192.168.8.182/24 dev eth0 2>/dev/null && log "removed stale 182"
ip route del default via 192.168.8.1 dev eth0 metric 100 2>/dev/null && log "removed manual default route"
ip rule del pref 31000 2>/dev/null && log "removed rule 31000"
# 5) show state
echo "== service.d =="; ls /data/adb/service.d/
echo "== interfaces =="; ls /sys/class/net/
echo "== eth0 =="; ip -4 -o addr show dev eth0
echo "== ethernet service =="; dumpsys ethernet 2>/dev/null | head -n 25

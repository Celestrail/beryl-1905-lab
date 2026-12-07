#!/system/bin/sh
# ethernet-pc-link.sh (wifi-shared-IP mode, v3, 2026-11-06)
# pc0 reuses the Wi-Fi address 192.168.8.181/24 on the switch LAN, so
# "wifi off = ethernet, same address": ADB 5555, scrcpy, and Samba keep
# using 192.168.8.181 regardless of which radio is live.
LOG=/data/local/tmp/ethernet-pc-link.log
MAC=MAC_32
PHONE_IF=pc0
PHONE_IP=192.168.8.181/24
PHONE_IPQ="inet 192.168.8.181/24 "
STALE1=10.253.94.2/30
STALE2=192.168.8.182/24
GW=192.168.8.1

log() { echo "$(date): $1" >> "$LOG"; }

ensure_pc0() {
  if ip link show "$PHONE_IF" >/dev/null 2>&1; then return 0; fi
  for d in /sys/class/net/eth[0-9]*; do
    [ -e "$d" ] || continue
    if [ "$(cat "$d/address")" = "$MAC" ]; then
      ifname=$(basename "$d")
      ip link set "$ifname" down
      ip link set "$ifname" name "$PHONE_IF"
      log "renamed $ifname to $PHONE_IF"
      break
    fi
  done
}

log "=== ethernet-pc-link.sh v3 (wifi-shared-IP) started ==="
while true; do
  ensure_pc0
  if ip link show "$PHONE_IF" >/dev/null 2>&1; then
    ip link set "$PHONE_IF" up
    ip -4 -o addr show dev "$PHONE_IF" | grep -q "inet $STALE1 " && { ip -4 addr del "$STALE1" dev "$PHONE_IF"; log "removed stale $STALE1"; }
    ip -4 -o addr show dev "$PHONE_IF" | grep -q "inet $STALE2 " && { ip -4 addr del "$STALE2" dev "$PHONE_IF"; log "removed stale $STALE2"; }
    ip -4 -o addr show dev "$PHONE_IF" | grep -q "$PHONE_IPQ" || { ip -4 addr add "$PHONE_IP" dev "$PHONE_IF"; log "added $PHONE_IP"; }
    ip route | grep -q "default via $GW dev $PHONE_IF" || { ip route add default via "$GW" dev "$PHONE_IF" metric 100; log "added default route metric 100"; }
    ip rule | grep -q "lookup main" || { ip rule add pref 31000 lookup main; log "added rule 31000 lookup main"; }
    ip rule | grep -q "12000:.*to 10\.253\.94\.0/30" && { ip rule del pref 12000; log "removed stale rule 12000"; }
  else
    log "phone if ($PHONE_IF) not present yet"
  fi
  sleep 5
done


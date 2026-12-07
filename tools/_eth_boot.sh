#!/system/bin/sh
# ethernet-pc-link.sh (switch-mode, 2026-11-06)
# Keeps pc0 on the switch subnet 192.168.8.0/24 as 192.168.8.182 with
# default route via 192.168.8.1, surviving reboots. Replaces the old
# point-to-point /30 (10.253.94.2) config from the previous direct-cable PC.
LOG=/data/local/tmp/ethernet-pc-link.log
MAC=MAC_32
PHONE_IF=pc0
PHONE_IP=192.168.8.182/24
OLD_IP=10.253.94.2/30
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

log "=== ethernet-pc-link.sh (switch mode) started ==="
while true; do
  ensure_pc0
  if ip link show "$PHONE_IF" >/dev/null 2>&1; then
    ip link set "$PHONE_IF" up
    # remove stale /30 if it somehow comes back
    ip -4 -o addr show dev "$PHONE_IF" | grep -q "inet $OLD_IP " && { ip -4 addr del "$OLD_IP" dev "$PHONE_IF"; log "removed stale $OLD_IP"; }
    ip -4 -o addr show dev "$PHONE_IF" | grep -q "inet $PHONE_IP " || { ip -4 addr add "$PHONE_IP" dev "$PHONE_IF"; log "added $PHONE_IP"; }
    ip route show | grep -q "default via $GW dev $PHONE_IF" || { ip route add default via "$GW" dev "$PHONE_IF" metric 100; log "added default route metric 100"; }
    ip rule show | grep -q "12000:.*to 10\.253\.94\.0/30" && { ip rule del pref 12000; log "removed stale rule pref 12000"; }
  else
    log "phone if ($PHONE_IF) not present yet"
  fi
  sleep 5
done


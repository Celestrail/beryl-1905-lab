#!/system/bin/sh
# Install switch-mode ethernet-pc-link.sh as persistent Magisk boot script
adb_install() {
  echo "-- processes matching ethernet/pc-link/eth_persist --"
  ps -A 2>/dev/null | grep -iE "ethernet|pc-link|eth_persist" | grep -v grep
  echo "-- log tail before install --"
  tail -n 5 /data/local/tmp/ethernet-pc-link.log
  # kill any old running loop
  pids=$(ps -A 2>/dev/null | grep -iE "ethernet-pc-link|eth_persist" | grep -v grep | awk '{print $2}')
  if [ -n "$pids" ]; then kill $pids 2>/dev/null; echo "killed old loops: $pids"; fi
  # back up then replace
  cp /data/adb/service.d/ethernet-pc-link.sh /data/adb/service.d/ethernet-pc-link.sh.bak-20261106 || echo "backup failed (may already exist)"
  cp /data/local/tmp/_eth_boot.sh /data/adb/service.d/ethernet-pc-link.sh
  chmod 755 /data/adb/service.d/ethernet-pc-link.sh
  echo "-- new script head installed --"
  head -n 8 /data/adb/service.d/ethernet-pc-link.sh
  # start it under the boot-script uid context (just launch detached as root)
  nohup /data/adb/service.d/ethernet-pc-link.sh >/dev/null 2>&1 &
  sleep 3
  echo "-- verify pc0 config --"
  ip -4 -o addr show dev pc0
  ip route show | grep default
  echo "-- done --"
}
adb_install

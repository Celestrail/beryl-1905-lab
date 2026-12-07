#!/system/bin/sh
# Check / ensure the phone-side scroll helper is running
ps_check() {
  for c in /proc/[0-9]*/cmdline; do
    tr '\0' ' ' < "$c" 2>/dev/null | grep -q "dex_qidian_phone_side_scroll" && { echo "RUNNING: $(tr '\0' ' ' < "$c")"; return 0; }
  done
  return 1
}
if ps_check; then
  echo "already running"
else
  echo "not running; starting..."
  nohup sh /data/local/tmp/dex_qidian_phone_side_scroll.sh >/data/local/tmp/dex_scroll.log 2>&1 &
  sleep 3
  ps_check && echo "started OK" || echo "FAILED to start"
fi

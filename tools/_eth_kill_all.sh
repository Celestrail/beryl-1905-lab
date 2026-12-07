#!/system/bin/sh
# Kill every running ethernet-pc-link loop by scanning /proc cmdlines
log() { echo "[kill] $1"; }
KILLED=""
for c in /proc/[0-9]*/cmdline; do
  if tr '\0' ' ' < "$c" 2>/dev/null | grep -q "ethernet-pc-link.sh"; then
    pid=$(echo "$c" | cut -d/ -f3)
    cmd=$(tr '\0' ' ' < "$c" 2>/dev/null)
    kill "$pid" 2>/dev/null && KILLED="$KILLED $pid($cmd)"
  fi
done
echo "killed:"
echo "  ${KILLED:-none}"
sleep 2
echo "recheck:"
for c in /proc/[0-9]*/cmdline; do
  tr '\0' ' ' < "$c" 2>/dev/null | grep -q "ethernet-pc-link.sh" && echo "  STILL ALIVE: $c"
done
echo "recheck done"

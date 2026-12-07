#!/system/bin/sh
echo "== service.d =="
ls /data/adb/service.d/ 2>/dev/null
ls /data/adb/post-fs-data.d/ 2>/dev/null
echo "== grep pc0 =="
grep -rl 'pc0\|ethernet-pc-link\|10.253.94' /data/adb/service.d/ /data/adb/post-fs-data.d/ /data/adb/modules/ 2>/dev/null
echo "== procs =="
ps -A | grep -iE 'ethernet-pc|pc-link' | grep -v grep

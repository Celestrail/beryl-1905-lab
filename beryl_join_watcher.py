"""Arm Beryl to CATCH a GENUINE 195 join (the only path that clears the last wall:
controller has no keypair -> 'skip auth' -> join completes via WPS-PBC + onboarding-code proof).
 [1] confirm Beryl is armed (njc/onboard=1, whitelist, live onboarding code, i1905d+gl-mesh alive)
 [2] launch a ~5-min BACKGROUND watcher on Beryl that logs, per 3s:
       - gl-mesh onboarding lines (PRECONFIG-CANDIDATE authorized / add nodes / scan finished / code / topology)
       - i1905d RX from the real beacons (e0:1f:2b / ac:8f:a9)
       - wpslist / topology join-flip detection
     -> /tmp/join_watch.log  (persists past this call)
 [3] print current onboarding code (to enter in 195's app if that route is chosen) + trigger instructions
"""
import os, sys, json, hashlib, time
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return (out or "").strip()

print("== [1] BERYL ARMED-STATE CHECK ==")
njc = bsh("uci -q get gl-mesh.@base[0].new_join_confirmed")
onb = bsh("uci -q get gl-mesh.@base[0].onboard")
wl  = bsh("cat /proc/gl-black_white_list/mesh_node")
mesh_alive = "i1905d" in bsh("ps 2>/dev/null | tr ' ' '\n' | grep -aE 'i1905d|gl-mesh' | sort -u")
code_raw = bsh("ubus call gl-mesh get_onbd_code 2>/dev/null")
code = ""
try:
    code = json.loads(code_raw).get("onbd_code",{}).get("code","")
except Exception:
    pass
print("  new_join_confirmed :", njc or "(UNSET)")
print("  onboard            :", onb or "(UNSET)")
print("  whitelist          :", wl.replace("\n"," | "))
print("  i1905d/gl-mesh alive:", mesh_alive)
print("  onboarding code    :", code or "(none serving)")
armed = (njc=="1" and onb=="1" and "MAC_17" in wl and "MAC_24" in wl and mesh_alive)
print("  ARMED:", "YES" if armed else "NO (re-check) ")

# make sure it's armed (idempotent) if not
if not armed:
    print("  -> re-arming (new_join_confirmed=1, onboard=1, gl-mesh restart)")
    bsh("uci set gl-mesh.@base[0].new_join_confirmed=1; uci set gl-mesh.@base[0].onboard=1; uci commit gl-mesh; /etc/init.d/gl-mesh restart 2>/dev/null; sleep 6", t=60)
    print("  re-armed; code now:", bsh("ubus call gl-mesh get_onbd_code 2>/dev/null"))

print("\n== [2] LAUNCH BACKGROUND WATCHER (~5 min) ==")
WATCH = r"""#!/bin/sh
LOG=/tmp/join_watch.log
: > $LOG
MG=$(wc -l < /var/log/gl-mesh 2>/dev/null);   [ -n "$MG" ] || MG=0
MI=$(wc -l < /var/log/i1905d.log 2>/dev/null); [ -n "$MI" ] || MI=0
echo "WATCH_START $(date '+%H:%M:%S') marker gl-mesh=$MG i1905d=$MI" >> $LOG
N=0
while [ $N -lt 100 ]; do
  N=$((N+1))
  TS=$(date '+%H:%M:%S')
  CURG=$(wc -l < /var/log/gl-mesh 2>/dev/null);   [ -n "$CURG" ] || CURG=0
  NG=$(awk -v m="$MG" 'NR>m' /var/log/gl-mesh 2>/dev/null | grep -aiE 'PRECONFIG|candidat|authorized|adding agent|add nodes|onboard|scan (started|finished)|join|wps|code|topolog|nil|error' | tail -n 40)
  MG=$CURG
  CURI=$(wc -l < /var/log/i1905d.log 2>/dev/null); [ -n "$CURI" ] || CURI=0
  NI=$(awk -v m="$MI" 'NR>m' /var/log/i1905d.log 2>/dev/null | grep -a 'RX src: e0:1f\|RX src: ac:8f' | tail -n 20)
  MI=$CURI
  [ -n "$NG" ] && echo "[$TS] gl-mesh: $NG" | tr '\n' '|' >> $LOG
  [ -n "$NG" ] && echo >> $LOG
  [ -n "$NI" ] && echo "[$TS] i1905d RX: $NI" | tr '\n' '|' >> $LOG
  [ -n "$NI" ] && echo >> $LOG
  WPS=$(ubus call gl-mesh get_wps_status 2>/dev/null)
  if echo "$WPS" | grep -aqE '"(joined|associated|online)"'; then
    echo "[$TS] *** JOIN FLIP DETECTED: $WPS" >> $LOG
  fi
  sleep 3
done
echo "WATCH_END $(date '+%H:%M:%S')" >> $LOG
"""
bsh("cat > /tmp/join_watch.sh <<'WW'\n%s\nWW\nrm -f /tmp/join_watch.log\nnohup sh /tmp/join_watch.sh >/dev/null 2>&1 &\nsleep 2" % WATCH, t=30)
time.sleep(3)
head = bsh("head -c 400 /tmp/join_watch.log 2>/dev/null; echo '---'; pgrep -f join_watch || ps 2>/dev/null | grep -a join_watch | grep -av grep | head -1")
print("  watcher started:", ("YES" if "WATCH_START" in head else "NO"))
print("  first log line :", head.splitlines()[0] if head.splitlines() else "(none yet)")

print("\n== [3] TRIGGER 195 (pick ONE) ==")
print("  current onboarding code: %s   (enter it in 195's app if using that route)" % (code or "?"))
print("  1) HOLD 195's WPS / EasyMesh button for ~5s   <- simplest, genuine PBC")
print("  2) Power-cycle 195 (it should auto-retry onboarding toward Beryl)")
print("  3) In the Nokia WiFi app / 195 web UI 'Add WiFi point', enter Beryl's onboarding code")
print("  Beryl is broadcasting i1905d invites on eth1/ra0/rax0/rax3 and watching for ~5 min.")
b.close()
print("WATCHER ARMED. Trigger 195, then tell me when done and I'll read /tmp/join_watch.log.")


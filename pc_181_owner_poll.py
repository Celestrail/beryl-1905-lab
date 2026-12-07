"""Record which MAC owns 18.1 over time (the two-roots domination timeline),
from the S9's ARP table (S9 is on 193's wifi, sees the root LAN). Appends to
pc_181_owner.log. Safe to run detached; kills after ~10 min."""
import subprocess, time
ADB = r"C:\Users\__USER__\AppData\Local\Microsoft\WinGet\Packages\Genymobile.scrcpy_Microsoft.Winget.Source_8wekyb3d8bbwe\scrcpy-win64-v5.0.1\adb.exe"
OUT = open("pc_181_owner.log", "a", buffering=1)
def log(m):
    l = time.strftime("%H:%M:%S") + " " + m
    print(l); OUT.write(l + "\n")
def s9(cmd):
    try:
        return subprocess.run([ADB, "shell", cmd], capture_output=True, text=True, timeout=15).stdout.strip()
    except Exception as e:
        return "ERR " + str(e)[:30]
# 193=MAC_17 ; 195=MAC_24
def owner():
    o = s9("ip neigh show 192.168.18.1")
    for line in o.split("\n"):
        if "18.1" in line or "192.168.18" in line:
            if "e01f2bd1b381" in line.lower() or "MAC_24" in line:
                return "195"
            if "ac8fa9fa8261" in line.lower() or "MAC_17" in line:
                return "193"
            # extract mac + state
            parts = line.split()
            mac = [p for p in parts if p.count(":") == 5]
            state = [p for p in parts if p in ("REACHABLE","STALE","DELAY","PERMANENT","PROBE","INCOMPLETE","FAILED")]
            return ("MAC=" + (mac[0] if mac else "?") + " " + (state[0] if state else ""))
    return "none"
log("=== 18.1 owner poller start ===")
last = ""
for i in range(120):   # ~10 min
    o = owner()
    ts = time.strftime("%H:%M:%S")
    mark = " *CHANGE*" if o != last else ""
    log("%s 18.1=%s%s" % (ts, o, mark))
    last = o
    time.sleep(5)
log("=== poller end ===")



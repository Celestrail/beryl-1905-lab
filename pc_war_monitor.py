"""Two-roots war monitor: PC side (18.3 NIC reach + 893a count) + S9 side
(ping 18.1/18.195, ARP owner of 18.1, current BSSID). One line per cycle to
pc_war_monitor.log. Run detached; safe to kill anytime."""
import os, sys, time, subprocess, datetime

ADB = r"C:\Users\__USER__\AppData\Local\Microsoft\WinGet\Packages\Genymobile.scrcpy_Microsoft.Winget.Source_8wekyb3d8bbwe\scrcpy-win64-v5.0.1\adb.exe"
OUT = open(os.path.join(os.getcwd(), "pc_war_monitor.log"), "a", buffering=1)
def log(m):
    line = time.strftime("%H:%M:%S") + " " + m
    print(line); OUT.write(line + "\n")

def pc_ping(ip):
    try:
        r = subprocess.run(["ping", "-n", "1", "-w", "1200", ip], capture_output=True, text=True, timeout=5)
        return "TTL=" in r.stdout
    except Exception:
        return False

def s9(cmd):
    try:
        r = subprocess.run([ADB, "shell", cmd], capture_output=True, text=True, timeout=20)
        return r.stdout.strip()
    except Exception as e:
        return "ERR " + str(e)[:40]

def s9_ping(ip):
    out = s9("ping -c 1 -W 2000 %s | tail -1" % ip)
    return "0% packet loss" in out or "1 received" in out

frame_marker = 0
def new_893a():
    # count hex frame lines in the 893a log
    try:
        n = 0
        with open(os.path.join(os.getcwd(), "pc_l1_893a_full.log"), "r", errors="replace") as f:
            for ln in f:
                s = ln.strip()
                if len(s) > 200 and all(c in "0123456789abcdef" for c in s[:200]):
                    n += 1
        return n
    except Exception:
        return -1

log("=== two-roots war monitor start ===")
for i in range(20):
    p1 = pc_ping("192.168.18.1"); p195 = pc_ping("192.168.18.195")
    s1 = s9_ping("192.168.18.1"); s195 = s9_ping("192.168.18.195")
    arp = s9("ip neigh show | grep -E '192\\.168\\.18\\.'")
    bssid = s9("dumpsys wifi | grep -E '^mWifiInfo' | head -1")
    frames = new_893a()
    log("PC->18.1:%s 18.195:%s | S9->18.1:%s 18.195:%s | 893a_frames:%d" % (p1, p195, s1, s195, frames))
    log("  s9-arp: " + " // ".join(arp.split("\n"))[:200])
    log("  s9-wifi: " + bssid[:150])
    time.sleep(45)
log("=== monitor end (8 min elapsed) ===")
OUT.close()


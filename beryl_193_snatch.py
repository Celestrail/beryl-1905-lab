"""Armed snatch unit for 193 (rootless cold-boot under Beryl br-lan topology).
Phase 0 recon: phone MAC on Beryl, Beryl Wi-Fi AP iface, i1905d path, current wpslist.
Phase 1 ARM: wait (<=5min) for user to tap the app demote on 193 -> is_rgwSerialNo empties.
Phase 2 WINDOW: deauth the phone off Beryl's Wi-Fi (starve the app re-lock),
               fire 193 reboot (rootless cold boot on Beryl L2), then watch i1905d for
               0x0007/0x0008 + conn_map + wpslist for a 3rd node.
All steps logged to beryl_193_snatch.log.
"""
import sys, os, time, re, json, datetime
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH

PASS = os.environ.get("NOKIA_PASS", "__NOKIA_UI_PASS__")
H193 = "192.168.8.193"
PHONE_IP = "192.168.8.153"
LOG = open(os.path.join(os.getcwd(), "beryl_193_snatch.log"), "w", buffering=1)

def log(m):
    line = datetime.datetime.now().strftime("%H:%M:%S") + " " + m
    print(line); LOG.write(line + "\n")

def ssh1(b, cmd, timeout=12):
    rc, out, err = b.run(cmd, timeout=timeout)
    return (out or "").strip()

# ---- Phase 0 recon ----
b = BerylSSH()
log("=== PHASE 0 RECON ===")
phone_mac = ssh1(b, "ip -4 neigh show %s 2>/dev/null | awk '{print $5}'" % PHONE_IP)
log("phone %s MAC on Beryl: %s" % (PHONE_IP, phone_mac or "?"))
wifis = ssh1(b, "hostapd_cli -i $(ls /etc/hostapd 2>/dev/null | head -1) list 2>/dev/null; iw dev 2>/dev/null | grep -E 'Iface|type'" , timeout=8)
log("Beryl radio ifaces:\n" + wifis[:300])
log("i1905d log: " + ssh1(b, "ls -l /var/log/i1905d.log 2>/dev/null")[:120])
wps = ssh1(b, "prplmesh_cli -c wpslist 2>/dev/null | head -20", timeout=15)
log("current wpslist:\n" + wps[:400])

# 193 CGI recon
bk = Beacon2(H193, "admin", PASS)
log("193 admin login: " + ("OK" if bk.login() else "FAIL"))
st = bk.get("mesh_status_web_app.cgi")
rgw = st.get("is_rgwSerialNo") if isinstance(st, dict) else None
log("193 is_rgwSerialNow: %s" % (json.dumps(rgw)[:120] if rgw is not None else "?"))
# (reboot CGI not probed: these CGIs may fire on any GET; trust it exists, fire only in Phase 2)

# ---- Phase 1 ARM ----
log("=== PHASE 1 ARM: tap the app's demote/reset on 193 now (<=5min) ===")
def is_rootless(s):
    """193 is off self-root when its own serial is no longer in is_rgwSerialNo.
    Covers both: empty list (rootless) OR [ALCLB2PC0001] (agent under PC-root)."""
    r = s.get("is_rgwSerialNo") if isinstance(s, dict) else None
    if r is None:
        return None  # unknown, keep polling
    return not any((x.get("SerialNumber") == "ALCLB2B28282") if isinstance(x, dict) else (x == "ALCLB2B28282") for x in r)

t_end = time.time() + 300
armed = False
while time.time() < t_end:
    try:
        s = bk.get("mesh_status_web_app.cgi")
        r = s.get("is_rgwSerialNo") if isinstance(s, dict) else None
        d = is_rootless(s)
        if d is True:
            log("WINDOW: 193 off self-root (is_rgwSerialNo=%s)" % json.dumps(r)[:120])
            armed = True
            break
    except Exception as e:
        log("poll err %s" % str(e)[:50])
    time.sleep(0.5)
if not armed:
    log("no rootless window in 5min; aborting (re-lock likely). Re-tap and rerun.")
    sys.exit(0)

# ---- Phase 2 WINDOW: cut phone + reboot 193 rootless ----
log("=== PHASE 2: cut phone off Beryl Wi-Fi + fire 193 reboot ===")
# deauth phone off Beryl's AP (starves the app's re-lock trigger)
if phone_mac:
    for ap in ("wlan0", "wlan1", "wlan2"):
        r = ssh1(b, "hostapd_cli -i %s deauth %s 2>/dev/null; echo rc=$?" % (ap, phone_mac), timeout=6)
    # marker-chain MAC drop (cleanly removable in Phase 3)
    ssh1(b, "iptables -N KICKPHONE 2>/dev/null; iptables -C INPUT -j KICKPHONE 2>/dev/null || iptables -I INPUT -j KICKPHONE; iptables -C FORWARD -j KICKPHONE 2>/dev/null || iptables -I FORWARD -j KICKPHONE; iptables -C KICKPHONE -m mac --mac-source %s -j DROP 2>/dev/null || iptables -A KICKPHONE -m mac --mac-source %s -j DROP" % (phone_mac, phone_mac), timeout=8)
log("phone %s cut (deauth+KICKPHONE chain); re-add later" % phone_mac)
# fire 193 reboot NOW (rootless, on Beryl br-lan)
try:
    rr = bk.get("reboot_web_app.cgi")
    log("193 reboot fired -> %s" % (json.dumps(rr)[:60] if isinstance(rr, dict) else str(rr)[:60]))
except Exception as e:
    log("reboot fire err %s" % str(e)[:80])

# ---- Watch i1905d for 193 0x0007/0x0008 + conn_map + wpslist ----
log("=== WATCH 4min: i1905d 0x0007/0x0008 + conn_map + wpslist ===")
base1905 = ssh1(b, "tail -n 4000 /var/log/i1905d.log 2>/dev/null | grep -c '0x0007\\|0x0008'" , timeout=10)
log("i1905d 0x0007/0x0008 baseline count: " + base1905)
t2 = time.time() + 240
seen = {}
while time.time() < t2:
    out = ssh1(b, "grep -aE '0x0007|0x0008' /var/log/i1905d.log 2>/dev/null | grep -ai 'ac8fa9fa8261\\|ALCLB2B28282\\|ac:8f' | tail -n 6", timeout=12)
    if out and out not in seen:
        seen[out] = time.time()
        for ln in out.splitlines():
            log("i1905: " + ln[:120])
    cm = ssh1(b, "prplmesh_cli -c conn_map 2>/dev/null | head -30", timeout=12)
    wl = ssh1(b, "prplmesh_cli -c wpslist 2>/dev/null | wc -l", timeout=12)
    if time.time() % 30 < 2:
        log("conn_map=%s wpslist_lines=%s" % (cm.replace('\n', ' | ')[:160], wl))
    # stop early if a 3rd wpslist entry (ALCLB2B28282) appears
    wlp = ssh1(b, "prplmesh_cli -c wpslist 2>/dev/null | grep -ai 'ALCLB2B28282'", timeout=12)
    if wlp:
        log("!!! 193 adopted into wpslist: " + wlp[:120])
        break
    time.sleep(2)
# ---- Phase 3 RESTORE: phone back on Beryl ----
ssh1(b, "iptables -C KICKPHONE -m mac --mac-source %s -j DROP 2>/dev/null && iptables -D KICKPHONE -m mac --mac-source %s -j DROP; iptables -C INPUT -j KICKPHONE 2>/dev/null && iptables -D INPUT -j KICKPHONE; iptables -C FORWARD -j KICKPHONE 2>/dev/null && iptables -D FORWARD -j KICKPHONE; iptables -F KICKPHONE 2>/dev/null; iptables -X KICKPHONE 2>/dev/null" % (phone_mac, phone_mac), timeout=8)
for ap in ("wlan0", "wlan1", "wlan2"):
    ssh1(b, "hostapd_cli -i %s deauth 2>/dev/null" % ap, timeout=4)  # force re-associate
log("Phase 3: KICKPHONE chain removed; phone free to re-associate")
log("=== DONE ===")


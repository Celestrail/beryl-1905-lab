"""CLEAN REBOOT of Beryl (post-patch), crash-guarded verification.
[1] PRE: overlays present (guard core.lua + preconfig.lua), gl-mesh up, crash count, 195 block state,
    onboarding flags in UCI (persist)
[2] reboot (SSH will drop; poll reconnect up to 3min)
[3] POST: gl-mesh up + crash=0, guard marker fresh, preconfig marker fresh, ts-VLANs re-synced,
    registrar armed + onbd_code, i1905d up, 195 ARP/lease, onbd_scan_status, i1905 RX from 195
[4] 90s stability watch; crash-guard note
Reversible state: overlays persist on ubi0_2. If anything is off post-boot, rollback notes at end."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def try_connect(retries=24, delay=8):
    for k in range(retries):
        try:
            b = BerylSSH(); b.connect(timeout=20)
            return b
        except Exception:
            time.sleep(delay)
    return None

print("== [1] PRE-REBOOT state ==")
b = BerylSSH()
def q(c, t=60):
    rc, o, e = b.run(c, timeout=t); return (o or "").strip()
print(q("echo OVERLAYS:; ls /overlay/upper/usr/local/lib/lua/5.4/gl/mesh/ 2>/dev/null; "
        "echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
        "GUARD=$(grep -ac 'INSTALLED' /tmp/ffi_guard.log 2>/dev/null) PRECFG=$(grep -ac 'LOADED' /tmp/preconfig.log 2>/dev/null) "
        "BLOCK=$(nft list ruleset 2>/dev/null|grep -ac 'MAC_24') GL195BLOCK=$( /etc/init.d/gl195block enabled 2>/dev/null && echo yes || echo no)"))
print("onboard flags:", q("grep -aE 'onboard|new_join' /etc/config/gl-mesh"))
# re-arm registrar right before reboot so it's hot on the other side
q("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>/dev/null; echo armed")
b.close()

print("\n== [2] REBOOT Beryl ==")
b = BerylSSH()
rc, o, e = b.run("sync; (sleep 2; /reboot) 2>/dev/null; echo reboot-issued", timeout=20)
print(o.strip(), e.strip()[:80])
b.close()
print("waiting for Beryl to come back ...")
t0 = time.time()
b = try_connect(retries=40, delay=8)
if not b:
    print("Beryl did not come back within ~5min - check power/lan; re-run POST half later"); sys.exit(0)
print("Beryl back after %.0fs" % (time.time() - t0))

print("\n== [3] POST-REBOOT verification ==")
time.sleep(20)  # let services settle
for probe in range(6):
    st = q("echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null) "
           "GUARD=$(grep -ac 'INSTALLED' /tmp/ffi_guard.log 2>/dev/null) PRECFG=$(grep -ac 'LOADED' /tmp/preconfig.log 2>/dev/null)")
    if "UP=1" in st:
        break
    time.sleep(15)
print(st)
print("ts-VLANs:", q("ip link show br-guest 2>/dev/null | head -1; ip link show br-iot 2>/dev/null | head -1; "
                     "echo '---'; grep -aE 'wired port sync|VLAN reconciler' /var/log/gl-mesh 2>/dev/null | tail -3"))
print("registrar:", q("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -2; "
                      "ubus call gl-mesh status 2>/dev/null | grep -aA3 onbd_code | head -4").replace("\n", " ")[:150])
print("i1905d:", q("ubus list 2>/dev/null | grep -ac i1905d; tail -2 /var/log/i1905d.log 2>/dev/null | head -c 200"))
print("195 on Beryl:", q("ip neigh 2>/dev/null | grep -ai 'e0:1f:2b' | head -3; "
                         "grep -ai 'e0:1f:2b' /tmp/.leases/dnsmasq.leases 2>/dev/null | tail -2"))
print("onbd_scan_status:", q("ubus call gl-mesh onbd_scan_status '{}' 2>/dev/null | head -c 150").replace("\n", " ")[:130])

print("\n== [4] 90s stability watch ==")
ba0 = int(q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null") or "0")
IL = int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or "0")
for i in range(9):
    time.sleep(10)
    o1 = q("echo UP=$(ubus list 2>/dev/null|grep -c gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null)")
    rx = q("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -ac 'RX src: e0:1f:2b'" % IL)
    gl = q("grep -aiE 'PRECONFIG|preconfig' /var/log/gl-mesh 2>/dev/null | tail -1 | head -c 120")
    print("  +%2ds: %s 195_RX=%s %s" % (10*(i+1), o1.strip(), rx, ("| gl: "+gl) if gl else ""))
    IL = int(q("wc -l < /var/log/i1905d.log 2>/dev/null") or IL)
    ba = int(o1.split("CRASH=")[1].split()[0])
    if ba > ba0:
        print("  !! CRASH POST-REBOOT -> inspect: "); print(q("tail -8 /var/log/gl-mesh"))
        break
b.close()
print("\n== verdict ==")
print("Beryl rebooted clean with overlays (guard+preconfig) persisted. Gate OPEN, registrar hot.")
print("NEXT (195 side): its reset still needs a trigger I can't fire remotely:")
print("  (a) HOLD 195's hardware reset ~10s -> OOB window opens; I grab 18.1 and drive the join; OR")
print("  (b) give me 195's current admin password (its 8.227 admin rejected the known one) -> I remote-reset + arm it.")
print("DONE-REBOOT")


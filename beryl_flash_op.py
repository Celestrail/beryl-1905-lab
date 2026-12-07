"""FLASH Beryl -> GL.iNet 4.11.2-op (open-source line, mt3000-op-4.11.2-op25_beta1 .bin, 80MB).
Config-PRESERVING (default sysupgrade, no -n): SSIDs/fan/AdGuardHome/ts-VLANs/gl-cloud survive.
Pre-flight: re-block 195 (nft), remove my overlay patches (/overlay/upper/usr/local) so new image boots stock.
Transfer: PC HTTP server :8000 -> Beryl wget (8.212 ICS) -> sha256 verify (PC vs Beryl).
Fire: detached sysupgrade (survives SSH drop).
Monitor: poll SSH up to 30 min; on reach: version/wifi/gl-mesh/195-block/status of overlays.
Recovery floor (if op line bad): 4.11.3 MTK tar on disk + GL reset-button recovery (192.168.1.1) + settings backup."""
import os, sys, time, hashlib, subprocess, socket
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

BIN = os.path.join(os.getcwd(), "mt3000-op-4.11.2-op25_beta1-1207-1124-1795510802.bin")
PC_SVR_IP = "192.168.8.212"

def q(c, t=60):
    b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()

print("== [0] PC: sha256 + start HTTP server :8000 ==")
h = hashlib.sha256()
with open(BIN, "rb") as f:
    for chunk in iter(lambda: f.read(1 << 20), b""): h.update(chunk)
SHA = h.hexdigest()
print("bin: %s  sha256=%s" % (os.path.basename(BIN), SHA))
svr = subprocess.Popen([sys.executable, "-m", "http.server", "8000"], cwd=os.getcwd(),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(2)
try:
    s = socket.create_connection(("127.0.0.1", 8000), 3); s.close(); print("http :8000 up on PC")
except Exception as e:
    print("http server failed:", e); sys.exit(1)

print("\n== [1] Beryl pre-flight ==")
print("free /tmp KB:", q("df -k /tmp | tail -1 | awk '{print $4}'"))
# crash guard: re-block 195 so stock gl-mesh stays calm during prep
q("nft add table inet gl_195block 2>/dev/null; "
  "nft add chain inet gl_195block filter_input '{ type filter hook input priority filter; }' 2>/dev/null; "
  "nft add rule inet gl_195block filter_input 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; "
  "nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority filter; }' 2>/dev/null; "
  "nft add rule inet gl_195block filter_fwd 'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null; "
  "/etc/init.d/gl195block start 2>/dev/null; echo blocked")
# strip my overlay patch files -> new image boots stock gl-mesh (re-apply post-flash if still needed)
print("removed overlay patches:", q("rm -rf /overlay/upper/usr/local; ls /overlay/upper/usr/local 2>&1 | head -1"))
print("gl-mesh up (stock core, 195 blocked):", q("ubus list 2>/dev/null|grep -ac gl-mesh"))

print("\n== [2] Beryl: wget image + verify ==")
rc = q("wget -q -O /tmp/mt3000-op.bin http://%s:8000/%s 2>&1; echo wget_rc=$?" % (PC_SVR_IP, os.path.basename(BIN)), t=600)
print("wget:", rc)
bsha = q("sha256sum /tmp/mt3000-op.bin 2>/dev/null | awk '{print $1}'")
print("sha256 beryl=%s" % bsha)
if bsha != SHA:
    print("!!! SHA MISMATCH - ABORTING, no flash"); q("rm -f /tmp/mt3000-op.bin"); sys.exit(1)
print("sha256 MATCH; size:", q("wc -c < /tmp/mt3000-op.bin"))

print("\n== [3] FIRE sysupgrade (config-preserving, detached) ==")
r = q("nohup sh -c 'echo flash-start $(date) >> /tmp/flash.log; "
      "sysupgrade /tmp/mt3000-op.bin >> /tmp/flash.log 2>&1; echo flash-exit=$? $(date) >> /tmp/flash.log' >/dev/null 2>&1 & "
      "sleep 8; tail -3 /tmp/flash.log 2>/dev/null; pgrep -f sysupgrade | head -2", t=60)
print(r)
time.sleep(20)
# confirm it either rejected (still up, error in log) or is flashing (reboot imminent)
log = q("tail -5 /tmp/flash.log 2>/dev/null")
print("flash.log:", log or "(empty - not started?)")
if "sysupgrade" not in log and "flash-start" not in log:
    print("flash did not start cleanly - aborting without reboot"); sys.exit(1)

print("\n== [4] monitor: wait for Beryl back (up to 30 min) ==")
svr_proc_alive = svr.poll() is None
print("(PC http server still serving: %s)" % svr_proc_alive)
back = False
for i in range(90):
    time.sleep(20)
    try:
        s = socket.create_connection(("192.168.8.1", 22), 6)
        s.close(); back = True
        print(" Beryl SSH reachable at +%ds" % (20*(i+1))); break
    except Exception:
        if (i+1) % 6 == 0: print(" ... +%ds still down" % (20*(i+1)))
if not back:
    print(">>> Beryl not back after 30 min. RECOVERY: hold 195-side... NO - on BERYL: hold reset button 10s -> 192.168.1.1 "
          "(GL recovery), then either re-flash the .bin there or restore 4.11.3 MTK. Settings are in backup tarball.")
    sys.exit(2)

print("\n== [5] post-flash verification ==")
print("openwrt_release:", q("cat /etc/openwrt_release 2>/dev/null | head -5"))
print("gl-sdk5-mesh pkg:", q("grep -aiE '^Package|^Version' /usr/lib/opkg/info/gl-sdk5-mesh.control 2>/dev/null | head -3"))
print("gl-mesh up:", q("ubus list 2>/dev/null|grep -ac gl-mesh"), "| crash:", q("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null"))
print("overlay patches state:", q("ls /overlay/upper/usr/local 2>&1 | head -2"))
print("config survived? glfan/adguardhome/ts-VLAN:", q("ls /etc/config/glfan /etc/config/adguardhome 2>/dev/null | head -3; uci -q get gl-mesh.@base[0].ts_guest_vid"))
print("WiFi SSIDs:", q("iw dev 2>/dev/null | grep -aE 'If (ra|rax)'; for r in ra0 rax0 rax3; do iw dev $r scan 2>/dev/null | grep -aiE 'SSID: ' | head -2; done | head -12"))
print("195 block active:", q("nft list table inet gl_195block 2>/dev/null | head -6 || echo none"))
print("193/195 ARP:", q("ip neigh 2>/dev/null | grep -aiE 'ac:8f:a9|e0:1f:2b' | head -4") or "(none yet)")
print("gl-mesh log tail:", q("tail -4 /var/log/gl-mesh 2>/dev/null | cut -c1-140"))

# stop the PC http server
try: svr.terminate()
except Exception: pass
print("\nDONE-FLASH  (next: verify luxuries, then if new gl-sdk5-mesh still has the broker bug / missing preconfig, "
      "re-author the two overlay patches against the NEW modules; then unblock 195 + re-fire reset -> adopt watch)")


"""Step 1: re-block 195 (calm the gateway) + read-only DISCOVERY of Beryl's custom/config surface.
No config changes. Produces a map of: /etc/config, custom init.d, crontabs, /root,
adguardhome location + data dir, fan/thermal config, opkg package list + state, gl-mesh/i1905d state dirs.
This map drives the real backup script."""
import os, sys, time, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def bsh1(cmd, t=45):
    for k in range(3):
        try:
            b = BerylSSH()
            rc, o, e = b.run(cmd, timeout=t)
            b.close()
            return (o or "").strip()
        except Exception:
            time.sleep(2)
    return "(ssh x3)"

# --- re-block 195 (idempotent; only adds if table absent) ---
print("== re-block 195 ==")
has = bsh1("nft list table inet gl_195block 2>/dev/null | head -1")
if "table" in has:
    print("gl_195block already present -> 195 blocked")
else:
    print(bsh1("nft add table inet gl_195block 2>/dev/null; "
               "nft add chain inet gl_195block filter_input '{ type filter hook input priority 0 '}' 2>/dev/null; "
               "nft add rule inet gl_195block filter_input ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; "
               "nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority 0 '}' 2>/dev/null; "
               "nft add rule inet gl_195block filter_fwd ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; "
               "nft list table inet gl_195block 2>/dev/null | head -6"))
print("gl-mesh alive (ubus):", "gl-mesh" in bsh1("ubus list 2>/dev/null"))

print("\n== /etc/config inventory ==")
print(bsh1("ls -la /etc/config/ 2>/dev/null"))

print("\n== custom init.d scripts (non-standard ones) ==")
print(bsh1("ls /etc/init.d/ 2>/dev/null | grep -viE '^(rcS|rcK|rcT|halt|poweroff|reboot|sysfixtime|sysntpd|umount|block-mount|firewall|network|ntpd|umhttpd|procd|procd-|syslogd|rpcd|ubus|shutter|dnsmasq|odhcpd|dropbear|uhttpd|usbmodeswitch|mount$)'"))

print("\n== crontabs ==")
print(bsh1("ls -la /etc/crontabs/ 2>/dev/null; echo '--- root crontab ---'; cat /etc/crontabs/root 2>/dev/null"))

print("\n== /root ==")
print(bsh1("ls -la /root/ 2>/dev/null"))

print("\n== /tmp custom (fan scripts, hooks) ==")
print(bsh1("ls -la /tmp/ 2>/dev/null | grep -iE 'fan|therm|hook|custom|gl-|adguard|ag' ; echo '--- /usr/bin/custom ---'; ls /usr/bin/ 2>/dev/null | grep -iE 'fan|therm|adguard|gl-' | head -30"))

print("\n== AdGuardHome: config + data locations ==")
print(bsh1("find / -xdev \\( -iname '*adguard*' -o -iname 'adguardhome*' \\) 2>/dev/null | grep -viE '/proc/|/sys/' | head -40"))
print("-- adguard opkg? --")
print(bsh1("opkg status 2>/dev/null | grep -i adguard"))

print("\n== fan / thermal config ==")
print(bsh1("grep -rilE 'fan|thermal|temperature|temp_c|cooling' /etc/config/ 2>/dev/null; echo '--- sysctl/hwmon ---'; ls /sys/class/thermal/ 2>/dev/null; ls /sys/class/hwmon/ 2>/dev/null; echo '--- pwm ---'; ls /sys/class/pwm/ 2>/dev/null"))

print("\n== opkg package state (full, for firmware build) ==")
print(bsh1("opkg status 2>/dev/null | wc -l; echo ---; opkg status 2>/dev/null | grep -v '^Config' | head -60"))

print("\n== gl-mesh / i1905d / prplmesh state dirs ==")
print(bsh1("ls -la /etc/config/gl-mesh 2>/dev/null && echo 'gl-mesh conf exists'; ls -la /etc/prplmesh 2>/dev/null; ls -la /etc/beerocks 2>/dev/null; ls /var/lib/ 2>/dev/null | head; echo '--- /opt/prplmesh ---'; ls /opt/prplmesh/ 2>/dev/null"))

print("\n== base firmware ==")
print(bsh1("cat /etc/openwrt_release 2>/dev/null; echo ---; cat /etc/gl-systeminfo 2>/dev/null | head -20; echo '--- revision ---'; cat /etc/revision 2>/dev/null; uname -a"))

print("\nDONE-DISCOVER")


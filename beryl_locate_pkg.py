"""Locate the real package manager + Beryl internet path + GL plugin mechanism on the open line.
Read-only, no state change. Decides: (A) Beryl can opkg-install gl-sdk5-mesh (needs internet),
(B) get Beryl internet via PC NAT bridge, or (C) install mesh from a local package (4.11.3 MTK tar
root, or the 4.11.2-op root)."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def q(c, t=40, retry=2):
    for a in range(retry+1):
        try:
            b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL: %s" % str(ex)[:45]
            time.sleep(6)

print("== [1] package manager (opkg vs apk) ==")
print("command -v:", q("command -v opkg apk 2>/dev/null") or "(none in PATH)")
print("bin search:", q("ls /usr/bin/opkg /usr/sbin/opkg /bin/opkg /usr/bin/apk 2>/dev/null") or "(none)")
print("/usr/lib/opkg:", q("ls /usr/lib/opkg 2>/dev/null | head -4 | tr '\\n' ' '") or "(absent)")
print("opkg.conf:", q("cat /etc/opkg.conf 2>/dev/null | head -8") or "(none)")
print("apk world has gl/mesh?:", q("apk world 2>/dev/null | grep -aiE 'gl-sdk|mesh|i1905|prpl|beerock' | head -8") or "(apk n/a)")

print("\n== [2] GL plugin / auto-install mechanism ==")
print("gl-sdk4-plugins present:", q("ls /usr/lib/opkg/info/gl-sdk4-plugins.control 2>/dev/null || echo absent"))
print("/root/.gl :", q("ls /root/.gl 2>/dev/null | tr '\\n' ' '") or "(none)")
print("plugin dirs:", q("ls -d /etc/gl-plugins* /usr/share/gl-plugins* /root/.gl/plugins 2>/dev/null") or "(none)")
print("gl-cloud running:", q("ps 2>/dev/null | grep -a 'gl-cloud' | grep -av grep | head -1 | cut -c1-90") or "(not running)")
print("gl-cloud log tail (plugin/install):", q("tail -8 /var/log/gl-cloud 2>/dev/null | grep -aiE 'plugin|install|mesh|sdk' | head -5") or "(no plugin lines / no log)")

print("\n== [3] Beryl internet (real) ==")
print("kmwan status:", q("ubus call kmwan status 2>/dev/null | grep -aE '\"up\"|wan_status|status' | head -4 | tr '\\n' ' '") or "(kmwan ubus empty)")
print("wan UCI:", q("uci show network.wan 2>/dev/null | tr '\\n' ' '")[:160])
print("routes:", q("ip route 2>/dev/null | head -8 | tr '\\n' ' '")[:260])
print("default gw:", q("ip route 2>/dev/null | grep -a 'default' | head -1") or "(NO default route)")
print("reach GL repo (curl):", q("timeout 8 curl -sI https://open.glfw.com 2>&1 | head -1") or "(curl n/a)")
print("reach 1.1.1.1:443 (tcp):", q("echo > /dev/tcp/1.1.1.1/443 2>/dev/null && echo ok || echo no") )

print("\n== [4] my PC on Beryl LAN (the NAT bridge source if needed) ==")
print("my lease (8.227 / bc or e4):", q("cat /tmp/dhcp.leases 2>/dev/null | grep -aiE '8\\.227|bc:fd:0c|e4:54:e8' | head -3") or "(none)")
print("br-lan up:", q("ip -o link show br-lan 2>/dev/null | head -1 | cut -c1-80"))
print("DONE-LOCATE2")

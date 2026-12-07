"""READ-ONLY recon: (1) does GL.iNet expose a steerable P2P/DPI app category and can
it be routed to a specific WAN leg? (2) which AdGuard client IP does the StarHub box
come in under? This decides C's P2P mechanism."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=45):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")

print("### 1) gl_dpi: categories + is P2P a category? + any per-app routing options")
q("echo '## gl_dpi full ##'; uci show gl_dpi 2>/dev/null | head -40; echo '## gl_dpi_category / app db ##'; ls /usr/share/gl_dpi* /etc/gl_dpi* /usr/lib/gl_dpi* 2>/dev/null; grep -rliE 'p2p|torrent|bittorrent|bitcomet' /usr/share/gl_dpi* /etc/gl_dpi* 2>/dev/null | head; echo '## does gl_dpi map category->uclink? ##'; grep -riE 'via|interface|uplink|wan|route' /etc/config/gl_dpi 2>/dev/null | head", "gl_dpi categories + p2p")

print("\n### 2) netifyd: can it steer a detected app to a specific interface? (strings)")
q("strings /usr/sbin/netifyd 2>/dev/null | grep -iE 'p2p|torrent|bittorrent|steer|uplink|via.*dev|route.*dev|iface|interface' | sort -u | head -30", "netifyd app-routing capability")

print("\n### 3) is there ANY UCI that routes app/dpi -> a specific uplink? (search all configs)")
q("grep -rliE 'dpi|p2p|app_categor|category' /etc/config 2>/dev/null | head; echo '---'; for f in /etc/config/gl_dpi_qos /etc/config/qos /etc/config/route_policy; do echo \"== $f ==\"; grep -iE 'category|p2p|via|uplink|route|dpi' $f 2>/dev/null | head; done", "UCI app->uplink steering")

print("\n### 4) AdGuard: which client IP is the StarHub box? (query log via API now that UI session exists, + arp for .221 vs .195)")
q("echo '## .221 arp (box itself?) ##'; ip neigh show 192.168.8.221 2>/dev/null; echo '## .195 arp (Nokia beacon?) ##'; ip neigh show 192.168.8.195 2>/dev/null; echo '## do starhub-domain queries log client=.195 or .221? (strings the AGH querylog) ##'; ls -la /etc/AdGuardHome/log* /etc/AdGuardHome/data/*.log 2>/dev/null; echo '## AGH clients config (persistent + auto-learned) ##'; grep -nA3 'persistent' /etc/AdGuardHome/config.yaml 2>/dev/null | head; echo '## try AGH clients API via the box (no auth since users:[]) ##'; timeout 8 curl -s http://127.0.0.1:3000/control/api/clients 2>/dev/null | head -c 800 || echo 'API no-auth still 401'", "box AdGuard client IP")

b.close()
print("\nDONE (read-only P2P-mechanism recon)")

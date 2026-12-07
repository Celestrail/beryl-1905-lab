"""Beryl: are the Wi-Fi backhaul VAPs actually up, and does i1905d track
wifi-backhaul state? (concrete confirmation the controller-side mesh-Wi-Fi
backhaul path is live, vs 193 CPE-side not exposing it.)
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def r1(c, t=30):
    rc, out, err = b.run(c, t)
    return (out or "").strip()

CMD = """
echo "=== hostapd backhaul VAPs (multi_ap_backhaul SSIDs) ==="
for f in /var/run/hostapd*.sock; do echo "-- $f"; hostapd_cli -a $f list 2>/dev/null; done
hostapd_cli list_all 2>/dev/null | grep -iE "interface|AP-|mode" | head -20
echo
echo "=== wifi-ifaces ==="
wifi ifstatus 2>/dev/null | grep -iE "wlan|ap|sta" | head -30
echo
echo "=== prplmesh bml (backhaul link map) ==="
/opt/prplmesh/bin/prplmesh_cli -c bml 2>/dev/null | head -30
echo
echo "=== i1905d wifi-backhaul/reconcile lines ==="
grep -iE "wifi_backhaul|reconcile_wifi_backhaul|backhaul_connected|bsta|backhaul_bss" /var/log/i1905d.log 2>/dev/null | tail -15
echo
echo "=== i1905d UCI ==="
uci show i1905d 2>/dev/null
"""
out = r1(CMD, 45)
print(out)
print("DONE")

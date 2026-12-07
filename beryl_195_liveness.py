"""Ground truth: is 195 actually alive on Beryl's LAN right now?
 [1] from Beryl: ping + ARP + current DHCP leases
 [2] is 195 emitting any i1905 / 89-3A traffic? (i1905d RX lines + a 20s passive sniff on Beryl side is not easy;
      check i1905d log for recent RX from e0:1f:2b)
 [3] Beryl wpslist/mesh_node state (did the re-arm change anything?)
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
    return out if out.strip() else "(empty)"

print("== [1] 195 liveness from Beryl ==")
print("ping:", bsh("ping -c 3 -W 1 192.168.8.195 2>&1 | tail -4", t=25))
print("arp:", bsh("cat /proc/net/arp | grep -E 'e0:1f:2b|192.168.8.195' ; echo '---'; arp -n 2>/dev/null | head", t=30))
print("dhcp leases:", bsh("cat /tmp/dhcp.leases 2>/dev/null; echo '--- ubus lan leases ---'; ubus call network.interface.lan status 2>/dev/null | head -40", t=30))

print("== [2] is 195 emitting i1905? ==")
print(bsh("echo '--- i1905d.log RX from e0:1f:2b (last 10) ---'; grep -ah 'RX src: e0:1f' /var/log/i1905d.log 2>/dev/null | tail -10; "
          "echo '--- i1905d.log last 15 lines (any iface activity) ---'; tail -n 15 /var/log/i1905d.log 2>/dev/null; "
          "echo '--- gl-mesh wld / 89-3A lines ---'; grep -ah 'wld\\|89.3A\\|893a' /var/log/gl-mesh /tmp/log/gl-mesh-wld 2>/dev/null | tail -8", t=40))

print("== [3] Beryl state after re-arm ==")
print("wpslist:", bsh("ubus call gl-mesh get_wps_status 2>/dev/null | head -40", t=30))
print("mesh_node:", bsh("cat /proc/gl-black_white_list/mesh_node", t=20))
print("scan status:", bsh("ubus call gl-mesh get_status 2>/dev/null | grep -aE 'onbd_scan|node_add|wps' ", t=30))
print("fresh code:", bsh("ubus call gl-mesh get_onbd_code 2>/dev/null", t=20))
print("i1905d pid:", bsh("pidof i1905d; pidof gl-mesh", t=20))
b.close()
print("DONE")

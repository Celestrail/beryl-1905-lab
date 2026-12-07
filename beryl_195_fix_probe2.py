"""195 FIX probe (read-only): grab 195's OOB BSS SSID/security, confirm it's still
searching, check GL AMX agent event + reachability. Decides the OOB-join route."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

CTR = "MAC_24"
b = BerylSSH()
def bsh(cmd, t=40):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(err: %s)" % str(e)[:40]

print("== [1] 195 OOB BSS full detail (SSID + security) ==")
print(bsh("iw dev rax0 scan 2>/dev/null | awk '/BSS MAC_28/{f=1} f{print} /^$/{if(f)f=0}' | head -30", t=60))
print("-- 2.4G OOB (.8a) --")
print(bsh("iw dev ra0 scan 2>/dev/null | awk '/BSS MAC_27/{f=1} f{print} /^$/{if(f)f=0}' | head -30", t=60))

print("\n== [2] is 195 still i1905-searching (recent RX)? ==")
print(bsh("grep -a 'RX src: %s' /var/log/i1905d.log 2>/dev/null | tail -4" % CTR))
print("-- i1905d log mtime (live?) --")
print(bsh("stat -c '%y' /var/log/i1905d.log 2>/dev/null; date"))

print("\n== [3] did gl-mesh ever get the prplmesh agent event for 195? ==")
print(bsh("grep -aiE 'e0:1f:2b|AgentConnected|Agent.Info|AMX.*agent' /var/log/gl-mesh /tmp/log/gl-mesh.00* 2>/dev/null | tail -12"))
print("-- gl-mesh last 10 lines (now) --")
print(bsh("tail -10 /var/log/gl-mesh 2>/dev/null | grep -avE 'CALL|RETURN|wait' | tail -6"))

print("\n== [4] reachability of 195's IPs from Beryl ==")
for ip in ("192.168.8.195", "192.168.8.199"):
    print("  %-15s ping -> %s" % (ip, bsh("ping -c1 -W1 %s 2>/dev/null | grep -ac 'bytes from'" % ip) or "dead"))
print("-- OOB-gateway guesses: is 195 now serving its OWN OOB LAN (192.168.1.1)? reach via its OOB WiFi only (can't test from Beryl) --")

print("\n== [5] open controller: current agent state (who are the 2) ==")
print(bsh("timeout 12 /opt/prplmesh/bin/prplmesh_cli -c status 2>&1 | head -c 400"))
print("-- beerocks controller: agent list (mac) --")
print(bsh("grep -aiE 'agent.*mac|adding agent|agent added|onboard' /tmp/beerocks/logs/beerocks_controller.log 2>/dev/null | tail -10"))

b.close()
print("\nDONE")


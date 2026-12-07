"""PATH A RECON (read-only, bounded). Establish the dual-stack reality before acting:
[1] Process map: beerocks_* vs i1905d vs gl-mesh - which are real, parentage, what /usr/sbin/i1905d actually IS
[2] Is the open beerocks controller a DISTINCT ungated onboarding surface, or GL-Lua-driven?
[3] 195 state from Beryl side: reachability, workmode, onboard flag, serial
[4] Which iface/radio does the open controller do i1905.1 onboarding on?
No mutations."""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=40):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [1] process map ==")
print(bsh("ps -w 2>/dev/null | grep -aiE 'beerocks|i1905d|gl-mesh|prplmesh|eco|hostifd' | grep -av grep | head -30"))
print("-- /usr/sbin/i1905d: native beerocks bin or eco-lua wrapper? --")
print(bsh("ls -la /usr/sbin/i1905d 2>/dev/null; file /usr/sbin/i1905d 2>/dev/null; head -c 12 /usr/sbin/i1905d | od -A n -t x1 2>/dev/null | head -1"))
print("-- running i1905d identity (exe + cmdline) --")
print(bsh("P=$(pidof i1905d | awk '{print $1}'); echo i1905d_pid=$P; ls -la /proc/$P/exe 2>/dev/null; tr '\\0' ' ' < /proc/$P/cmdline 2>/dev/null; echo"))
print("-- beerocks binaries on box --")
print(bsh("ls -la /opt/prplmesh/bin/ 2>/dev/null | head; for x in beerocks_controller beerocks_agent beerocks_fronthaul; do echo \"### $x\"; ls -la /opt/prplmesh/bin/$x 2>/dev/null; file /opt/prplmesh/bin/$x 2>/dev/null | head -1; done"))

print("\n== [2] is the open controller GL-driven or independent? ==")
print("-- init scripts that start prplmesh/beerocks vs gl-mesh --")
print(bsh("ls /etc/init.d/ 2>/dev/null | grep -aiE 'prpl|beerocks|mesh|i1905'; echo --; for f in /etc/init.d/prplmesh /etc/init.d/beerocks* ; do [ -e \"$f\" ] && echo \"### $f\" && head -30 \"$f\"; done 2>/dev/null | head -60"))
print("-- beerocks_controller parent process (PPID) --")
print(bsh("P=$(pidof beerocks_controller 2>/dev/null | awk '{print $1}'); echo controller_pid=$P; [ -n \"$P\" ] && grep -aE 'PPid' /proc/$P/stat 2>/dev/null | awk '{print $2, \"is ppid\"}'; [ -n \"$P\" ] && ls -la /proc/$(awk '{print $4}' /proc/$P/stat 2>/dev/null)/exe 2>/dev/null"))
print("-- what ubus/AMX objects does the open controller expose (its own status) --")
print(bsh("ubus list 2>/dev/null | grep -aiE 'prpl|beerocks|onboard|mesh' | head -15"))

print("\n== [3] 195 state (from Beryl) ==")
print("-- reachability --")
print(bsh("ping -c1 -W1 192.168.8.195 2>/dev/null | grep -aE 'bytes|ttl' | head -1 || echo unreachable"))
print("-- workmode + onboard flag via its web API (?chk) --")
print(bsh("timeout 8 curl -sk 'https://192.168.8.195/login_app.cgi?chk' 2>/dev/null | head -c 600; echo"))
print("-- 195 DHCP lease on Beryl (host/ip/bridge) --")
print(bsh("cat /tmp/dhcp.leases 2>/dev/null | grep -ai 'e0:1f:2b' | head; cat /var/lib/misc/dnsmasq.leases 2>/dev/null | grep -ai 'e0:1f:2b' | head"))

print("\n== [4] open controller onboarding iface ==")
print("-- beerocks_fronthaul/agent ifaces --")
print(bsh("P=$(pidof beerocks_fronthaul 2>/dev/null | awk '{print $1}'); echo fh_pid=$P; [ -n \"$P\" ] && tr '\\0' ' ' < /proc/$P/cmdline 2>/dev/null; echo; ls -la /proc/$P/fd 2>/dev/null | grep -aiE 'ra0|rax|eth' | head"))
print("-- which radios beerocks uses --")
print(bsh("ls /opt/prplmesh/etc 2>/dev/null | head; grep -aiE 'ra0|rax|ifname|interface|radio' /opt/prplmesh/etc/*.json /opt/prplmesh/etc/* 2>/dev/null | head -12"))

b.close()
print("\nDONE")

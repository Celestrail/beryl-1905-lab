"""DIAGNOSE + FIX C2/C3: why did the service write fail (rc=127)? Confirm base64,
verify firewall mark actually applied, and write wired_only via SFTP (not shell echo)."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from beryl_ssh import HOST, USER, PORT, _PW
import paramiko
b = BerylSSH()
def q(cmd, label, timeout=45):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")

print("### A) what exists now / what's missing")
q("echo '## which base64 ##'; command -v base64 || echo 'NO base64 (busybox) -> that is the 127'; echo '## /etc/init.d/wired_only present? ##'; ls -la /etc/init.d/wired_only 2>/dev/null || echo 'MISSING (write failed)'; echo '## firewall MARK rules actually in UCI? ##'; uci show firewall | grep -iE 'StarHub-box-to-wired|P2P-src-agnostic|set_mark|0x302' | head; echo '## did firewall reload install the mark? (nft) ##'; nft list ruleset 2>/dev/null | grep -iE '0x302|meta mark' | head; echo '## iptables mangle ##'; iptables -t mangle -L FORWARD -n 2>/dev/null | grep -iE '0x302|MARK' | head", "state diagnosis")

# write the service via SFTP (reliable, no shell quoting/base64 dependency)
print("\n### B) write /etc/init.d/wired_only via SFTP + chmod + enable + start")
svc = r'''#!/bin/sh /etc/rc.common
# wired_only: force mark-0x302 traffic (StarHub box .221 + P2P dest-ports) to the
# wired StarHub fibre leg (eth0). Keeps 192.168.8.0/24 local on br-lan so the box
# still reaches AdGuard/DHCP; everything else egresses eth0. Re-resolves the eth0
# default gateway every 300s. Unmarked traffic keeps netifyd ECMP (A).
USE_PROCD=1
PROCD_PREFIX=wired_only

_wired_gw() {
    local gw
    gw="$(ip route show default table main | awk '/dev eth0/{print $3; exit}')"
    [ -z "$gw" ] && gw="$(uci -q get network.wan.gateway)"
    echo "$gw"
}

_apply() {
    local gw="$(_wired_gw)"
    [ -z "$gw" ] && { echo "wired_only: no wired gateway yet" >&2; return 0; }
    ip route replace 192.168.8.0/24 dev br-lan scope link table 64000 2>/dev/null
    ip route replace default via "$gw" dev eth0 table 64000 2>/dev/null
    ip rule add priority 10000 fwmark 0x302 lookup 64000 2>/dev/null
    echo "wired_only: mark 0x302 -> table 64000 (LAN local, rest via $gw dev eth0)"
}

_teardown() {
    ip rule del priority 10000 fwmark 0x302 lookup 64000 2>/dev/null
}

start_service() {
    procd_open_instance wired_only
    procd_set_param command /bin/sh -c "_apply; while :; do sleep 300; _apply; done"
    procd_set_param stop "/bin/sh -c '_teardown'"
    procd_set_param respawn 10 5 5
    procd_set_param stdout 1
    procd_set_param stderr 1
    procd_set_param exit 0:1
    procd_set_param netdev eth0
    procd_close_instance
}
stop_service() { procd_kill wired_only wired_only || true; }
shutdown_service() { _teardown; }
'''
sftp = b.client.open_sftp()
with sftp.open('/etc/init.d/wired_only', 'w') as f:
    f.write(svc)
sftp.close()
print("wrote /etc/init.d/wired_only via SFTP")
q("chmod +x /etc/init.d/wired_only && /etc/init.d/wired_only enable && /etc/init.d/wired_only start && echo 'service enabled + started' && sleep 2 && echo '## verify table + rule + proofs ##' && ip route show table 64000 && echo '---rule---' && ip rule show | grep 0x302 && echo '---.221 marked -> fibre---' && ip route get 1.1.1.1 from 192.168.8.221 fwmark 0x302 2>/dev/null | head -3 && echo '---.221 to its router (must stay LAN, not eth0)---' && ip route get 192.168.8.1 from 192.168.8.221 fwmark 0x302 2>/dev/null | head -2 && echo '---P2P 45000 -> fibre---' && ip route get 1.1.1.1 dport 45000 fwmark 0x302 2>/dev/null | head -3 && echo '---unmarked still ECMP---' && ip route get 8.8.8.8 2>/dev/null | head -4 && echo '---egress sanity---' && timeout 8 curl -s -o /dev/null -w 'google204=%{http_code} ' http://www.google.com/generate_204 && echo ok", "install + verify wired_only", 60)

b.close()
print("\nDONE. If firewall mark wasn't in nft, do: /etc/init.d/firewall reload")

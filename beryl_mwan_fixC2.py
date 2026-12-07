"""FIX C: write the helper + procd init via HEREDOC (base64 & SFTP both unavailable),
apply, and verify. PREROUTING mark (0x302) for P2P dest-ports + from-.221 rule ->
table 64000 (LAN local, rest->eth0 fibre)."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=60):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:300])

# ---- write /usr/bin/wired_only.sh (the logic) via heredoc ----
helper = r'''#!/bin/sh
# wired_only helper: keep StarHub box (.221) + P2P (dest-port signature) on the
# WIRED StarHub fibre leg (eth0). Idempotent; re-applies each cycle so upstream
# reconfig is safe. Unmarked traffic keeps netifyd ECMP (A).
BOX=192.168.8.221
P2P_PORTS="45000 1337 4661 4665 51413 6689 6881 6883 8080 8088 8378 9094 10225"
TBL=64000

wired_gw() {
    gw="$(ip route show default table main | awk '/dev eth0/{print $3; exit}')"
    [ -z "$gw" ] && gw="$(uci -q get network.wan.gateway)"
    echo "$gw"
}

_flush_p2p_marks() {
    for p in $P2P_PORTS; do
        for proto in tcp udp; do
            iptables -t mangle -D PREROUTING -p $proto --dport $p -j MARK --set-xmark 0x302 2>/dev/null
        done
    done
}

install_once() {
    gw="$(wired_gw)"
    [ -z "$gw" ] && { echo "wired_only: no wired gateway yet" >&2; return 0; }
    # routing table 64000: LAN stays local, everything else out the fibre
    ip route replace 192.168.8.0/24 dev br-lan scope link table $TBL 2>/dev/null
    ip route replace default via "$gw" dev eth0 table $TBL 2>/dev/null
    # the pinned StarHub box, by source
    ip rule del from "$BOX" lookup $TBL 2>/dev/null
    ip rule add priority 11000 from "$BOX" lookup $TBL 2>/dev/null
    # P2P by mark (source-agnostic)
    ip rule del fwmark 0x302 lookup $TBL 2>/dev/null
    ip rule add priority 11100 fwmark 0x302 lookup $TBL 2>/dev/null
    # PREROUTING marks for P2P dest ports (early enough to affect forwarding route)
    _flush_p2p_marks
    for p in $P2P_PORTS; do
        for proto in tcp udp; do
            iptables -t mangle -A PREROUTING -p $proto --dport $p -j MARK --set-xmark 0x302 2>/dev/null
        done
    done
    echo "wired_only: box $BOX + P2P -> table $TBL via $gw dev eth0"
}

teardown() {
    ip rule del from "$BOX" lookup $TBL 2>/dev/null
    ip rule del fwmark 0x302 lookup $TBL 2>/dev/null
    _flush_p2p_marks
}

case "$1" in
    run)     install_once; while :; do sleep 300; install_once; done ;;
    install) install_once ;;
    stop)    teardown ;;
    *) echo "usage: $0 {run|install|stop}" >&2; exit 1 ;;
esac
'''

init = r'''#!/bin/sh /etc/rc.common
USE_PROCD=1
PROCD_PREFIX=wired_only
start_service() {
    procd_open_instance main
    procd_set_param command /usr/bin/wired_only.sh run
    procd_set_param stop /usr/bin/wired_only.sh stop
    procd_set_param respawn 10 5 5
    procd_set_param stdout 1
    procd_set_param stderr 1
    procd_set_param exit 0:1
    procd_set_param netdev eth0
    procd_close_instance
}
stop_service() { procd_kill wired_only main || true; }
'''

# write helper
h = helper.replace('WIR_HELPER_EOF','')
cmd1 = "cat > /usr/bin/wired_only.sh <<'WIR_HELPER_EOF'\n" + helper.strip() + "\nWIR_HELPER_EOF\nchmod +x /usr/bin/wired_only.sh && sh -n /usr/bin/wired_only.sh && echo 'helper written + syntax ok' && wc -l /usr/bin/wired_only.sh"
q(cmd1, "write /usr/bin/wired_only.sh", 40)

# write init
cmd2 = "cat > /etc/init.d/wired_only <<'WIR_INIT_EOF'\n" + init.strip() + "\nWIR_INIT_EOF\nchmod +x /etc/init.d/wired_only && sh -n /etc/init.d/wired_only && echo 'init written + syntax ok' && wc -l /etc/init.d/wired_only"
q(cmd2, "write /etc/init.d/wired_only", 40)

print("\n## apply live (fresh: stop any stale, enable, start, verify)")
q("/etc/init.d/wired_only stop 2>/dev/null; /etc/init.d/wired_only enable; /usr/bin/wired_only.sh install; sleep 1; echo '--- table 64000 ---'; ip route show table 64000; echo '--- ip rules ---'; ip rule show | grep -E '64000|0x302'; echo '--- P2P marks in PREROUTING (count) ---'; iptables -t mangle -S PREROUTING 2>/dev/null | grep -c '0x302'", "apply wired_only", 40)

print("\n## VERIFY: marked P2P + box route to fibre, LAN stays local, unmarked keeps ECMP, egress fine")
q("echo '== marked P2P (fwmark 0x302) -> should be dev eth0 =='; ip route get 1.1.1.1 fwmark 0x302 2>/dev/null | head -3; "
  "echo '== box .221 by source -> should be dev eth0 =='; ip route get 1.1.1.1 from 192.168.8.221 2>/dev/null | head -3; "
  "echo '== box .221 -> its own router .1 (must stay br-lan, NOT eth0) =='; ip route get 192.168.8.1 from 192.168.8.221 2>/dev/null | head -2; "
  "echo '== UNMARKED 8.8.8.8 -> netifyd ECMP (may be eth0 or sta1, multipath) =='; ip route get 8.8.8.8 2>/dev/null | head -4; "
  "echo '== egress sanity =='; timeout 8 curl -s -o /dev/null -w 'google204=%{http_code} ' http://www.google.com/generate_204; echo ok; "
  "echo '== LAN up =='; ip -4 -o addr show br-lan | head -1", "C final verify", 60)

b.close()
print("\nDONE. Rollback C: /etc/init.d/wired_only stop; /etc/init.d/wired_only disable; /usr/bin/wired_only.sh stop; rm -f /etc/init.d/wired_only /usr/bin/wired_only.sh; uci -q del dhcp.@host[6].tag; uci commit dhcp")

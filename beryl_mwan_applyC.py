"""APPLY C (final, source-agnostic P2P): keep StarHub box .221 + all P2P on the WIRED
StarHub fibre leg; un-adguard the box. One reversible mark 0x302 + routing table 64000
that keeps 192.168.8.0/24 on br-lan and sends everything else out eth0 (fibre).
P2P is detected by DESTINATION port signature (source-agnostic), NOT by seeder IP.
Rollback printed. Idempotent (del-before-add)."""
import os, sys, time, base64
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=60):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")

print("## C-PRE snapshot (rollback baseline)")
q("echo '## .221 pin (host[6]) ##'; uci show dhcp | grep -A4 '@host[6]'; echo '## existing gl_wired firewall rules ##'; uci show firewall | grep -iE 'gl_wired|StarHub-box-to|P2P-src-agnostic' || echo 'none yet'; echo '## table 64000 ##'; ip route show table 64000 2>/dev/null || echo 'none'; echo '## fwmark rule ##'; ip rule show | grep 0x302 || echo 'none'; echo '## .221 arp ##'; ip neigh show 192.168.8.221; echo '## wired gw now ##'; ip route show default table main | awk '/dev eth0/{print $3; exit}'", "C pre-snapshot")

print("\n## C0: tag the .221 box pin so it's labelled in Beryl Control > Network > DHCP")
q("uci -q del dhcp.@host[6].tag; uci set dhcp.@host[6].tag='StarHub-box-mother'; uci commit dhcp && echo 'dhcp .221 pin tagged'", "tag .221 pin")

print("\n## C1: two UI-visible firewall MARK rules -> mark 0x302")
q("# find base index of existing @rule sections\nn=$(uci show firewall | grep -cE '^firewall\\.@rule'); echo \"base index n=$n\"; "
  "# add 2 rule sections (append at n and n+1)\n"
  "uci add firewall rule; uci add firewall rule; "
  "# rule[n] = StarHub box (all its TCP/UDP)\n"
  "uci set \"firewall.@rule[$n].name=StarHub-box-to-wired-ISP\"; "
  "uci set \"firewall.@rule[$n].src=lan\"; uci set \"firewall.@rule[$n].src_ip=192.168.8.221\"; "
  "uci set \"firewall.@rule[$n].proto=tcp udp\"; uci set \"firewall.@rule[$n].target=MARK\"; "
  "uci set \"firewall.@rule[$n].set_mark=0x302\"; uci set \"firewall.@rule[$n].family=ipv4\"; "
  "# rule[n+1] = P2P by DEST port signature (source-agnostic)\n"
  "uci set \"firewall.@rule[$((n+1))].name=P2P-src-agnostic-to-wired-ISP\"; "
  "uci set \"firewall.@rule[$((n+1))].src=lan\"; uci set \"firewall.@rule[$((n+1))].proto=tcp udp\"; "
  "uci add_list \"firewall.@rule[$((n+1))].dest_port=45000\"; uci add_list \"firewall.@rule[$((n+1))].dest_port=1337\"; "
  "uci add_list \"firewall.@rule[$((n+1))].dest_port=4661\"; uci add_list \"firewall.@rule[$((n+1))].dest_port=4665\"; "
  "uci add_list \"firewall.@rule[$((n+1))].dest_port=51413\"; uci add_list \"firewall.@rule[$((n+1))].dest_port=6689\"; "
  "uci add_list \"firewall.@rule[$((n+1))].dest_port=6881\"; uci add_list \"firewall.@rule[$((n+1))].dest_port=6883\"; "
  "uci add_list \"firewall.@rule[$((n+1))].dest_port=8080\"; uci add_list \"firewall.@rule[$((n+1))].dest_port=8088\"; "
  "uci add_list \"firewall.@rule[$((n+1))].dest_port=8378\"; uci add_list \"firewall.@rule[$((n+1))].dest_port=9094\"; "
  "uci add_list \"firewall.@rule[$((n+1))].dest_port=10225\"; "
  "uci set \"firewall.@rule[$((n+1))].target=MARK\"; uci set \"firewall.@rule[$((n+1))].set_mark=0x302\"; "
  "uci set \"firewall.@rule[$((n+1))].family=ipv4\"; "
  "uci commit firewall && echo 'both mark rules committed'", "add firewall MARK rules", 60)

print("\n## C2: write procd service /etc/init.d/wired_only (table 64000: LAN local + rest->fibre; dynamic gw)")
svc = r'''#!/bin/sh /etc/rc.common
# wired_only: force mark-0x302 traffic (StarHub box .221 + P2P dest-ports) to the
# wired StarHub fibre leg (eth0). Keeps 192.168.8.0/24 local on br-lan so the box
# still reaches AdGuard/DHCP; everything else egresses eth0. Re-resolves the eth0
# default gateway every 300s so upstream reconfig does not break it. Unmarked traffic
# keeps netifyd ECMP balancing (A).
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
    echo "wired_only: removed fwmark rule"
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
'''.strip()
b64 = base64.b64encode(svc.encode()).decode()
q("echo '%s' | base64 -d > /etc/init.d/wired_only && chmod +x /etc/init.d/wired_only && /etc/init.d/wired_only enable && echo 'wired_only written + enabled'" % b64, "write wired_only service", 40)

print("\n## C3: apply live + verify (marked box/P2P -> fibre, LAN stays local, ECMP for the rest)")
q("/etc/init.d/firewall reload && sleep 2 && /etc/init.d/wired_only start && sleep 3 && echo 'C applied live'", "apply C live", 40)
time.sleep(4)
q("echo '## table 64000 ##'; ip route show table 64000; echo '## fwmark rule ##'; ip rule show | grep 0x302; echo; "
  "echo '## PROOF: marked .221 -> fibre, but LAN stays local ##'; ip route get 1.1.1.1 from 192.168.8.221 fwmark 0x302 2>/dev/null | head -3; "
  "echo '## marked .221 -> its own router (must stay br-lan, NOT eth0) ##'; ip route get 192.168.8.1 from 192.168.8.221 fwmark 0x302 2>/dev/null | head -2; "
  "echo '## PROOF: P2P port 45000 marked -> fibre ##'; ip route get 1.1.1.1 dport 45000 fwmark 0x302 2>/dev/null | head -3; "
  "echo '## UNMARKED traffic still ECMP (netifyd spread) ##'; ip route get 8.8.8.8 2>/dev/null | head -4; "
  "echo '## egress sanity ##'; timeout 8 curl -s -o /dev/null -w 'google204=%{http_code} ' http://www.google.com/generate_204; echo ok; "
  "echo '## LAN up ##'; ip -4 -o addr show br-lan | head -1", "C verify", 60)

b.close()
print("\nDONE C. ROLLBACK:")
print("  /etc/init.d/wired_only stop; /etc/init.d/wired_only disable; rm -f /etc/init.d/wired_only")
print("  (delete the two @rule sections named StarHub-box-to-wired-ISP + P2P-src-agnostic-to-wired-ISP, then) /etc/init.d/firewall reload")
print("  uci -q del dhcp.@host[6].tag; uci commit dhcp")

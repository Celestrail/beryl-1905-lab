"""READ-ONLY: identify the mother's StarHub box (172.17.5.68 vs .4) and how it
reaches Beryl (s2s/tailscale/zerotier). Confirm AdGuard is filtering it.
Also enumerate AdGuard's known clients via its Web API (127.0.0.1:3000)."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=60):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")

print("## 1) which tunnel reaches the mother's place? (s2s / tailscale / zerotier)")
q("echo '## gl-s2s UCI ##'; uci show gl-s2s 2>/dev/null | head -40; echo; echo '## tailscale UCI ##'; uci show tailscale 2>/dev/null | head -20; echo; echo '## zerotier UCI ##'; uci show zerotier 2>/dev/null | head -20", "tunnel UCI configs")

print("## 2) what do 172.17.5.68 / 172.17.5.4 respond to? (ICMP per target, 2 pkts)")
q("echo '== 172.17.5.68 =='; ping -c2 -W1 172.17.5.68 2>&1 | tail -2; echo '== 172.17.5.4 =='; ping -c2 -W1 172.17.5.4 2>&1 | tail -2", "ping the two remote IPs")

print("## 3) AdGuardHome registered clients (Web API) - find the box's client IP + is it filtered?")
q("echo '== all AGH clients =='; timeout 8 curl -s http://127.0.0.1:3000/control/api/clients 2>/dev/null | head -c 3000; echo; echo '== client configs (per-client blocklist bypass state) =='; timeout 8 curl -s http://127.0.0.1:3000/control/api/clients/config 2>/dev/null | head -c 2000", "AGH clients via Web API")

print("## 4) has AdGuard actually filtered starhub domains? (query log / stats)")
q("echo '## AGH data dir ##'; ls -la /etc/AdGuardHome/data 2>/dev/null | head -15; echo '## recent starhub/mediacorp querylog entries ##'; ls /etc/AdGuardHome/workers 2>/dev/null | head; echo '## logread AGH ##'; logread -e 2000 2>/dev/null | grep -iE 'AdGuardHome' | grep -iE 'starhub|mediacorp|sh-ifs|172.17.5' | tail -15; echo '(if empty: query-log check via API)'; timeout 8 curl -s 'http://127.0.0.1:3000/control/api/stats/query' 2>/dev/null | head -c 500; echo", "AGH filtering evidence")

print("## 5) which remote IP actually sends DNS through AdGuard? (conntrack sample for 172.17.5.x :53)")
q("timeout 5 conntrack -L 2>/dev/null | grep -E '172.17.5.(68|4)' | head -10; echo '--- if no conntrack, raw sample: wait 10s for any flow ---'; timeout 10 conntrack -E -o 2>/dev/null | grep -E '172.17.5' | head -10 || echo 'no live 172.17.5 flows at this moment'", "live conntrack for remote box")

print("## 6) the two 172.17.5.0/32 static routes - which uplink do they use?")
q("echo '## route to .68 ##'; ip route get 172.17.5.68 2>/dev/null | head -3; echo '## route to .4 ##'; ip route get 172.17.5.4 2>/dev/null | head -3; echo '## the UCI routes behind them ##'; uci show network | grep -E \"@route\" ", "172.17.5.x route layout")

b.close()
print("\nDONE (read-only)")

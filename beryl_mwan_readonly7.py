"""READ-ONLY batch 7: VALID per-leg egress test. The /dev/tcp test failed because
ash (busybox) is not bash. Use python3 socket bind-to-source-IP (forces that
leg's route) - real, read-only, no state mutation. Also test the p2p-block."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd):
    rc, out, err = b.run(cmd, timeout=45)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, cmd[:95]))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("err:", err[:200])

print("### 0) is python3 on the box? (valid TCP test needs it)")
q("which python3 python 2>/dev/null; python3 -c 'print(\"py3 ok\")' 2>&1")

print("\n### 1) REAL per-leg egress (bind source-IP forces that leg's route; 0=connected)")
q("python3 -c 'import socket; s=socket.socket(); s.settimeout(6); s.bind((\"116.87.201.156\",0)); print(\"eth0 443:\", s.connect_ex((\"1.1.1.1\",443)))' 2>&1")
q("python3 -c 'import socket; s=socket.socket(); s.settimeout(6); s.bind((\"10.239.12.43\",0)); print(\"sta1 443:\", s.connect_ex((\"1.1.1.1\",443)))' 2>&1")

print("\n### 2) sta1 egress to HTTP (port 80) - the generic web case")
q("python3 -c 'import socket; s=socket.socket(); s.settimeout(8); s.bind((\"10.239.12.43\",0)); print(\"sta1 80:\", s.connect_ex((\"1.1.1.1\",80)))' 2>&1; python3 -c 'import socket; s=socket.socket(); s.settimeout(8); s.bind((\"10.239.12.43\",0)); print(\"sta1 443 to 8.8.8.8:\", s.connect_ex((\"8.8.8.8\",443)))' 2>&1")

print("\n### 3) P2P-block test: sta1 to a high/p2p port (6881=torrent, 8080)")
q("for p in 6881 8080 443 80; do python3 -c \"import socket,sys; s=socket.socket(); s.settimeout(6); s.bind(('10.239.12.43',0)); print('sta1 port $p:', s.connect_ex(('1.1.1.1',$p)))\" 2>&1; done; echo '(0=connected, 113/other=filtered/closed - on 1.1.1.1 most non-443 ports will be closed regardless, so compare eth0 vs sta1 behavior)')")

print("\n### 4) SAME p2p-port test on eth0 (control: are these ports closed on BOTH, or blocked only on mobile?)")
q("for p in 6881 8080 443; do python3 -c \"import socket; s=socket.socket(); s.settimeout(6); s.bind(('116.87.201.156',0)); print('eth0 port $p:', s.connect_ex(('1.1.1.1',$p)))\" 2>&1; done")

print("\n### 5) confirm 10.239.12.x is actually the phone's MOBILE tethering net (gateway .58 = the phone)")
q("ip neigh show 10.239.12.58 2>/dev/null; echo '--- phone on mobile? its own default gw on this net ---'; arp -n 2>/dev/null | grep 10.239.12")

b.close()
print("\nDONE (read-only)")

"""READ-ONLY recon 9: nail the EXACT persistent primitives for C (firewall-mark +
policy routing on a wired-only table). No writes."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=60):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")

print("## A) does this fw4 accept `target MARK`? existing rule examples on the box")
q("uci show firewall 2>/dev/null | grep -iE \"config rule|target|dest_port|src_ip|redirect|option family\" | head -40", "current firewall rules (examples of target/family usage)")
q("echo '## is fw4 the stack?'; which fw4 fw 2>/dev/null; fw4 info 2>/dev/null | head -4; echo '## does fw4 -v show any MARK in its schema?'; timeout 8 strings $(which fw4 2>/dev/null) 2>/dev/null | grep -iE 'target.*MARK|MARK.*target' | head -5", "fw4 presence + MARK support")

print("## B) how does GL.iNet persist custom ip rules / routing tables (reboot-safe)?")
q("echo '## rc.local / rc.common patterns'; ls /etc/rc.local 2>/dev/null; cat /etc/rc.local 2>/dev/null | head -20; echo '## procd init.d that add ip rules'; grep -rlsE 'ip rule add|ip route add|ip table' /etc/init.d 2>/dev/null | head; echo '## existing non-default routing tables (besides main)'; ip route show table cache 2>/dev/null | head; ip rule show 2>/dev/null", "persistence patterns + custom tables")

print("## C) confirm the seeding client IP (PC) is stable + its current default selection")
q("ip neigh show 192.168.8.227 2>/dev/null; echo '---'; ip route get 8.8.8.8 from 192.168.8.227 2>/dev/null | head -3", "PC IP + baseline routing")

print("## D) quick P2P-port test: does the mobile leg actually block P2P trackers (tcp to a p2p port)?")
q("echo '== P2P port reachability per leg (nc -z, conservative set) =='; for p in 6881 8000 1337 8378; do e=$(timeout 4 nc -z -w 2 116.87.201.156 $p 2>/dev/null && echo open || echo closed); s=$(timeout 6 nc -z -w 3 10.239.12.43 $p 2>/dev/null && echo open || echo closed); echo \"port $p: wired=$e mobile=$s\"; done; echo '(note: these test the boxs own source, a coarse proxy; carrier p2p-block is the real signal you already saw with seeding)')", "P2P port probe per leg", 60)

b.close()
print("\nDONE (read-only recon 9)")

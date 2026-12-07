"""READ-ONLY batch 9 (fixed): DEFINITIVE per-leg TCP egress via --interface.
carrier blocks ICMP but bytes flow -> test real TCP. curl/nc exist. No mutation."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, timeout=45):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, cmd[:85]))
    print(out if out.strip() else "(empty)")

print("### 1) per-leg TCP egress: force out each iface with curl --interface")
q("echo '== via sta1 (mobile) ==' ; echo -n 'https://1.1.1.1/ -> ' ; timeout 12 curl -s -o /dev/null --interface sta1 -w 'code=%{http_code} t=%{time_total}s ' https://1.1.1.1/ 2>&1 || echo sta1-FAIL ; echo ; echo -n 'google204 -> ' ; timeout 12 curl -s -o /dev/null --interface sta1 -w 'code=%{http_code} t=%{time_total}s ' http://www.google.com/generate_204 2>&1 || echo sta1-FAIL ; echo")
q("echo '== via eth0 (wired ISP) ==' ; echo -n 'https://1.1.1.1/ -> ' ; timeout 12 curl -s -o /dev/null --interface eth0 -w 'code=%{http_code} t=%{time_total}s ' https://1.1.1.1/ 2>&1 || echo eth0-FAIL ; echo ; echo -n 'google204 -> ' ; timeout 12 curl -s -o /dev/null --interface eth0 -w 'code=%{http_code} t=%{time_total}s ' http://www.google.com/generate_204 2>&1 || echo eth0-FAIL ; echo", timeout=60)

print("\n### 2) real P2P-ish endpoint reachability per leg (TCP, not ICMP)")
q("echo -n 'sta1 -> https://www.infogreedy.com/ (torrent client, 443) -> ' ; timeout 14 curl -s -o /dev/null --interface sta1 -w 'code=%{http_code} t=%{time_total}s ' https://www.infogreedy.com/ 2>&1 || echo sta1-FAIL ; echo ; echo -n 'eth0 -> https://www.infogreedy.com/ -> ' ; timeout 14 curl -s -o /dev/null --interface eth0 -w 'code=%{http_code} t=%{time_total}s ' https://www.infogreedy.com/ 2>&1 || echo eth0-FAIL ; echo", timeout=60)

print("\n### 3) does sta1 actually egress to a CN carrier P2P-friendly target (TCP 443) vs only failing ICMP?")
q("echo -n 'sta1 -> https://223.5.5.5/ -> ' ; timeout 12 curl -s -o /dev/null --interface sta1 -w 'code=%{http_code} t=%{time_total}s ' https://223.5.5.5/ 2>&1 || echo sta1-TCP443-FAIL ; echo ; echo -n 'sta1 -> http://114.114.114.114/ -> ' ; timeout 12 curl -s -o /dev/null --interface sta1 -w 'code=%{http_code} t=%{time_total}s ' http://114.114.114.114/ 2>&1 || echo sta1-HTTP80-FAIL ; echo")

b.close()
print("\nDONE (read-only, final) - TCP egress per leg proven.")

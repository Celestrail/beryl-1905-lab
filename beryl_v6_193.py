"""Reach 193's management UI over IPv6 link-local from Beryl (bypasses the IPv4 .8.1 conflict)."""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH

b = BerylSSH()
LL = "fe80::ae8f:a9ff:fefa:8261%br-lan"
# probe 193 UI ports over v6 link-local, https + http
for proto in ["https", "http"]:
    port = 443 if proto == "https" else 80
    rc, out, err = b.run(
        "curl -k -s -m 8 -o /dev/null -w '%%{http_code}' %s://%s:%d/ 2>/dev/null" % (proto, LL, port),
        timeout=20)
    code = out.strip()
    print("%s://%s:%d -> %s" % (proto, LL, port, code or "no-response"))

# If http_code is a real number (not 000), fetch the page to confirm it's the Nokia UI
for proto, port in [("https", 443), ("http", 80)]:
    rc, out, err = b.run(
        "curl -k -s -m 8 %s://%s:%d/ 2>/dev/null | head -c 400" % (proto, LL, port),
        timeout=20)
    if out.strip() and "000" not in out[:1]:
        print("\n---- page body via %s v6 ----" % proto)
        print(out[:500])
        break

b.close()

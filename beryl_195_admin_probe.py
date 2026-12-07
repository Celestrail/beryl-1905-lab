"""From Beryl (reachable vantage): is 195's admin surface up? Can I trigger its mesh-agent/WPS remotely?
 [1] port probe 192.168.8.195 : 80/443/8080/8443 (nc)
 [2] GL.iNet /rpc login to 195 from Beryl with admin/__PSK_CANDIDATE__ (curl) -> device + work_mode + wps + mesh methods
 [3] if reachable: read 195's current work_mode + any wps/mesh onboarding trigger method
"""
import os, sys, json, hashlib
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=90):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] port probe 195 from Beryl ==")
for port in (80, 443, 8080, 8443, 8080, 5000):
    r = bsh("nc -z -w 3 192.168.8.195 %d 2>&1 && echo OPEN || echo closed" % port, t=15)
    print("  port %-6s : %s" % (port, r.strip() or "(no output)"))

print("== [2] GL.iNet /rpc to 195 from Beryl (admin/__PSK_CANDIDATE__) ==")
# Reuse the challenge/login flow via Beryl's curl + the gl_router crypt (run on Beryl? no - python here)
# Simpler: Beryl has curl; do the raw HTTP. But the crypt sha256_crypt is python-only.
# Instead: do the whole GL RPC login FROM Beryl's python? Beryl likely has no python.
# => Do the RPC login locally (PC) but pointed at 195 via Beryl as proxy is overkill.
# The PC->195:80 timeout is the blocker for local RPC. Test whether Beryl->195:80 works first (nc above).
# If 80 is OPEN on Beryl, try the GL login over Beryl with curl: read /rpc challenge, compute? 
# curl can't do sha256_crypt. So: fetch challenge+nonce from Beryl via curl, bring back, compute locally, POST.
print(bsh("curl -s -m 8 http://192.168.8.195/rpc -H 'Content-Type: application/json' -d '{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"challenge\",\"params\":{\"username\":\"admin\"}}' 2>&1 | head -c 500", t=30))
b.close()
print("PHASE-1 DONE - next: if 80 open, do the full GL login+methods to find the remote trigger; else physical power-cycle is required.")


"""Open-line mesh restore, stage 1: apk + Beryl internet.
[1] apk setup: /etc/apk (world/repo), apk world count, GL repo URLs
[2] Beryl uplink diagnosis: sta1 state (uci kmwan/wifi), ping gw, curl GL repo + 1.1.1.1, logread wan lines
[3] if no uplink: one gentle `ifdown sta1; ifup sta1` + kmwan restart, re-test
[4] if uplink: apk update; apk search for gl-mesh/i1905d/beerocks packages
NO install yet - stage 2 decides package + install. Read-mostly; sta1 flap only if needed."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def q(c, t=40, retry=2):
    for a in range(retry+1):
        try:
            b = BerylSSH(); rc,o,e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL: %s" % str(ex)[:45]
            time.sleep(6)

print("== [1] apk setup ==")
print("apk:", q("command -v apk; apk version 2>/dev/null | head -1"))
print("/etc/apk dir:", q("ls /etc/apk/ 2>/dev/null | tr '\\n' ' '") or "(none)")
print("repositories:", q("cat /etc/apk/repositories 2>/dev/null | head -10") or q("apk repository -v 2>/dev/null | head -5") or "(none)")
print("apk world count:", q("apk world 2>/dev/null | wc -l"), "| gl/mesh entries:", q("apk world 2>/dev/null | grep -aiE 'gl-|mesh|prpl|beerock|i1905' | tr '\\n' ' ") or "(none)")

print("\n== [2] uplink diagnosis ==")
print("uci sta1:", q("uci show wireless.wan_sta 2>/dev/null | head -4 | tr '\\n' ' '; uci -q get wireless.wan_sta.enabled")[:200] or "(no wan_sta; check kmwan)")
print("kmwan uci:", q("uci show kmwan 2>/dev/null | grep -aiE 'wan1|sta1|wifi|backup' | head -6 | tr '\\n' ' ")[:300] or "(none)")
print("route:", q("ip route 2>/dev/null | grep -a default") or "(NO default route)")
gw = q("ip route 2>/dev/null | grep -a 'default' | head -1 | awk '{print $3}'")
print("gw:", gw or "(none)")
if gw:
    print("ping gw:", q("ping -c2 -W2 %s 2>&1 | tail -1" % gw)[:100])
print("curl 1.1.1.1:443 :", q("timeout 8 curl -sI -o /dev/null -w '%%{http_code}' https://1.1.1.1/ 2>&1 | head -1"))
print("curl GL repo hint:", q("timeout 10 curl -s -o /dev/null -w '%%{http_code}' https://open.glfw.com/ 2>&1 | head -1"))
print("logread wan/sta1:", q("logread -e 2>/dev/null | grep -aiE 'sta1|kmwan|wan ' | tail -6 | cut -c1-140") or "(no logread output)")

print("\n== [3] gentle uplink refresh (only if dead) ==")
ext = q("timeout 8 curl -s -o /dev/null -w '%%{http_code}' https://1.1.1.1/ 2>&1 | head -1").strip()
if ext not in ("200","301","302","403","404"):
    print("external reach %s -> refreshing sta1" % ext)
    print(q("ifdown sta1 2>&1 | head -2; sleep 4; ifup sta1 2>&1 | head -3; sleep 8; ip route | grep -a default; echo > /dev/tcp/1.1.1.1/443 2>/dev/null && echo tcp-ok || echo tcp-no", t=90)[:400])
    time.sleep(5)
else:
    print("external already reachable (%s) - no flap needed" % ext)
print("curl 1.1.1.1 now:", q("timeout 8 curl -s -o /dev/null -w '%%{http_code}' https://1.1.1.1/ 2>&1 | head -1"))

print("\n== [4] apk update + mesh package discovery ==")
up = q("apk update 2>&1 | tail -4", t=180)
print("apk update:", up[:300])
if "CONNFAIL" not in up and ("error" not in up.lower() or "sync" in up.lower()):
    print("search gl-* :", q("apk search 'gl-*' 2>/dev/null | head -15")[:400])
    print("search mesh/i1905 :", q("apk search 'mesh' 'i1905' 'beerocks' 'prpl' 2>/dev/null | head -15")[:400])
print("\nSTAGE1-DONE (stage 2: install the found mesh pkg + bring up gl-mesh/i1905d + re-test 195 adopt)")

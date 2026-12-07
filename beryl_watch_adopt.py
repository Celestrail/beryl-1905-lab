"""beryl_watch_adopt.py - one-shot adopt capture (run after cabling 195 into 193, or when 195 powers up).
Pols Beryl every 20s for ~10min: i1905d RX lines (beacon families), wpslist membership flips,
onbd_scan_status transitions. Appends to beryl_adopt_watch.log. Stops early on first RX or wpslist change."""
import os, sys, time, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

DUR = int(os.environ.get("W", "600"))      # seconds
STEP = 20
LOG = os.path.join(os.getcwd(), "beryl_adopt_watch.log")
RE = r"ac:8f:a9|e0:1f:2b|ALCLB2"          # 193 / 195 / nokia serial strings

def stamp():
    return time.strftime("%H:%M:%S")

def logline(s):
    s = "%s %s" % (stamp(), s)
    print(s)
    with open(LOG, "a") as f:
        f.write(s + "\n")

b = BerylSSH()
_, out, _ = b.run("grep -c 'RX' /var/log/i1905d.log 2>/dev/null; grep -c '' /var/log/i1905d.log", timeout=20)
base_lines = out.strip().split()
base_rx = int(base_lines[0]) if base_lines else 0
logline("watch start; i1905d.log total=%s new_rx_before=%d" % ("?".join(base_lines) if base_lines else "?", base_rx))

def wpslist():
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
    h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
    ws = G.rpc("call", [sid, "mesh", "get_wps_status", {}]).get("result", {})
    st = G.rpc("call", [sid, "mesh", "get_status", {}]).get("result", {}).get("status", {})
    return ws.get("wpslist", []), st.get("onbd_scan_status"), st.get("node_add_status")

G.login("root", os.environ.get("GLPW", "__GLPW__"))
last_macs = set()
try:
    wl0, scan0, add0 = wpslist()
    last_macs = set(e.get("mac") for e in wl0)
    logline("baseline wpslist=%s scan=%s add=%s" % (json.dumps(wl0)[:200], scan0, add0))
except Exception as e:
    logline("baseline rpc err: %s" % str(e)[:100])
last_macs = set(last_macs) - {"MAC_09"}   # ignore self

end = time.time() + DUR
fired = False
while time.time() < end:
    time.sleep(STEP)
    # i1905d log: new RX lines mentioning beacon families
    _, out, _ = b.run("grep 'RX' /var/log/i1905d.log | grep -aiE '%s' | tail -12" % RE, timeout=20)
    rx = out.strip()
    new_rx = rx != ""
    if new_rx:
        for ln in rx.splitlines():
            logline("RX> " + ln[:200])
    # wpslist membership
    try:
        wl, scan, add = wpslist()
        macs = set(e.get("mac") for e in wl) - {"MAC_09"}
        states = {e.get("mac"): e.get("status") for e in wl if e.get("mac") in macs}
        if macs != last_macs or scan not in ("idle",):
            logline("wpslist=%s scan=%s add=%s" % (json.dumps(wl)[:300], scan, add))
            if macs - last_macs:
                fired = True
            last_macs = macs
    except Exception as e:
        logline("poll rpc err %s" % str(e)[:80])
    if fired:
        logline("ADOPTION DETECTED - capturing full i1905d RX tail + topology")
        _, out, _ = b.run("grep 'RX' /var/log/i1905d.log | tail -30; echo ---; tail -10 /var/log/i1905d.log", timeout=20)
        for ln in out.strip().splitlines():
            logline("CAP> " + ln[:220])
        break

# final state snapshot
try:
    wl, scan, add = wpslist()
    logline("watch end; wpslist=%s scan=%s add=%s" % (json.dumps(wl)[:300], scan, add))
except Exception as e:
    logline("end rpc err %s" % str(e)[:80])
b.close()
print("DONE (%s)" % ("fired early" if fired else "full window"))



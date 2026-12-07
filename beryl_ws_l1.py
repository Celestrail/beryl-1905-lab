"""websocket L1 keypair on 193 (nonce path is dead) + does 193's i1905d joiner answer Beryl's
AP_AUTOCONFIGURATION_SEARCH? Try websoc L1 session with L1Key/PreSharedKey, fire AddBeacon +
zerotouch start/poll under it; then read Beryl i1905d for any 193/195-family RX (search/response)."""
import os, sys, time, json, hashlib, socket
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
from beryl_ssh import BerylSSH
import gl_router as G

BERYL = "a2831544f5fdb6ed"
KY, PSK = "__KY_193__", "__PSK_1P__"          # 193's QR L1 keypair
PAIRS = [("193", "192.168.8.193", "__NOKIA_UI_PASS__"), ("195", "192.168.8.195", "__PSK_CANDIDATE__")]

def code(m): print("[CODE] " + m)

# 193 websoc L1 attempt (the archive's beryl_193_l1zero flow, condensed)
app = Beacon2("192.168.8.193", "admin", "__NOKIA_UI_PASS__")
print("193 web login:", "OK" if app.login() else "FAIL")
if app.sid:
    tok = app.token or ""
    # zerotouch with L1Key/PSK appended (privileged key exchange), several variants
    for body, label in [
        ("act=AddBeacon&BeaconSrn=%s&L1Key=%s&PreSharedKey=%s" % (BERYL, KY, PSK), "AddBeacon Beryl + L1Key/PSK"),
        ("act=zeroTouchOnboard&L1Key=%s&PreSharedKey=%s" % (KY, PSK), "zeroTouchOnboard + L1Key/PSK"),
        ("act=setRootBeacon&BeaconSrn=%s" % BERYL, "setRootBeacon"),
    ]:
        data = ("csrf_token=%s&%s" % (tok, body)) if tok else body
        code("193 POST /whw_zerotouchonb_app.cgi | %s" % label)
        try:
            r = app.s.post(app.base + "/whw_zerotouchonb_app.cgi", data=data, timeout=15)
            print("   -> %d %s" % (r.status_code, r.text.strip()[:150]))
        except Exception as e:
            print("   err:", str(e)[:80])

# Beryl i1905d: any 193/195-family RX to Beryl's AP_AUTOCONFIGURATION_SEARCH in the last ~2 min?
b = BerylSSH()
rc, out, _ = b.run(
    "echo '== last 2 min i1905d: Beryl SEARCH + any nokia-family RX =='; "
    "tail -n 300 /var/log/i1905d.log 2>/dev/null | grep -aE 'AP_AUTOCONFIG|src: (ac:8f:a9:fa:82|e0:1f:2b:d1)' | tail -20; "
    "echo '== ANY nokia-family RX since 16:18 (post-demote) =='; "
    "awk -v t='2026/12/05 16:18' '$0>t' /var/log/i1905d.log 2>/dev/null | grep -aE 'RX src: (ac:8f:a9:fa:82|e0:1f:2b:d1)' | tail -8; "
    "echo '(if blank, the beacons are NOT answering Beryl's search = i1905d joiner off)'",
    timeout=40)
print(out)

# is 193's own i1905d even running? check its process (via its web CGI state / its own log if reachable)
rc, out, _ = b.run(
    "echo '== Beryl i1905d RX count by family MAC (whole log) =='; "
    "grep -aE 'RX src: (ac:8f:a9:fa:82|e0:1f:2b:d1)' /var/log/i1905d.log 2>/dev/null | wc -l; "
    "echo '== latest Beryl TX types (is it still SEARCHing?) =='; "
    "grep -a 'TX src' /var/log/i1905d.log 2>/dev/null | tail -5",
    timeout=40)
print(out)
b.close()
print("DONE")





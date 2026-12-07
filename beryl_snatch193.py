"""Execute the user's trick on Beryl's side:
1) discover 195 (Device.2) sub-objects + supported methods (radio/AP disable primitive)
2) disable 195's radios (temp), restart i1905d for a fresh unmasked root assert
3) watch 193 for ~3 min: new 1905 message types / conn_map radios / GL wpslist
4) re-enable 195's radios (auto-restore) and re-report
"""
import sys, os, time, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH
import gl_router as G

PW = os.environ.get("GLPW", "__GLPW__")
b = BerylSSH()
def run(label, cmd, timeout=25):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s ====" % label)
    print(out.strip()[:1200] or "(empty)")
    print()

# --- 1) discover ---
run("Device.2 (195) sub-objects",
    "ubus list 2>/dev/null | grep 'Network.Device.2' | grep -v 'Device.2$' | head -20")

# method dump trick: call with a bogus method -> 'Method not found' lists supported
for obj in ["X_PRPLWARE-COM_WiFiController.Network.Device.2.RADIO.1",
            "X_PRPLWARE-COM_WiFiController.Network.Device.2.RADIO.2",
            "X_PRPLWARE-COM_WiFiController.Network.Device.2.ACCESS_POINT.1"]:
    rc, out, err = b.run("ubus call '%s' __noop__ 2>&1 | head -15" % obj, timeout=15)
    if "Method not found" in out or "method" in out.lower():
        print("==== %s methods ====" % obj)
        print(out.strip()[:800])
        print()

# --- 2) temp-disable 195 radios ---
disabled = []
for obj in ["X_PRPLWARE-COM_WiFiController.Network.Device.2.RADIO.1",
            "X_PRPLWARE-COM_WiFiController.Network.Device.2.RADIO.2"]:
    for method, payload in [("SetProperties", '{"used": false}'),
                            ("SetRadioProperties", '{"used": false}')]:
        rc, out, err = b.run("ubus call '%s' %s '%s' 2>&1 | head -8" % (obj, method, json.dumps(payload)), timeout=15)
        o = (out + err).strip()
        if "error" in o.lower() or "not found" in o.lower() or "invalid" in o.lower():
            continue
        print("disabled: %s via %s -> %s" % (obj, method, o[:150]))
        disabled.append((obj, method))
        break

if not disabled:
    print("no ODL radio-disable primitive found; fallback: check gl-mesh ubus methods below")
    run("gl-mesh real methods (bogus call)", "ubus call gl-mesh __noop__ 2>&1 | head -25")

# fresh root assert: restart i1905d
run("restart i1905d", "/etc/init.d/i1905d restart 2>&1 || /etc/init.d/gl-mesh restart 2>&1 || echo no-init-script")
time.sleep(5)

# --- 3) watch 193 ~3 min ---
rc, out, _ = b.run("wc -l < /var/log/i1905d.log", timeout=10)
baseline_lines = int(out.strip() or "0")
print("\n=== 193 watch (3 min), i1905d.log lines at T0: %d ===" % baseline_lines)
last = None
t0 = time.time()
while time.time() - t0 < 180:
    time.sleep(30)
    rc, out, err = b.run(
        "awk 'NR>%d' /var/log/i1905d.log 2>/dev/null | grep 'ac:8f:a9' | grep -oE 'type: 0x[0-9a-f]+ [A-Z_0-9]+' | sort | uniq -c | sort -rn | head -6"
        " ; echo ---CONNMAP---; /opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A4 'ac:8f:a9' | grep -cE 'RADIO' ; echo ---LEASE---; ip -o -4 neigh | grep -c 'ac:8f:a9'"
        % baseline_lines, timeout=30)
    block = out.strip()
    nr = "0"
    if "---CONNMAP---" in block:
        mid = block.split("---CONNMAP---")[1].split("---LEASE---")[0].strip()
        nr = mid.splitlines()[0].strip() if mid else "0"
    s = "193-msg-types:\n" + block.split("---CONNMAP---")[0].strip() + "\n193-radio-lines=%s" % nr
    if s != last:
        print("[%s]" % time.strftime("%H:%M:%S"))
        print(s[:600])
        last = s
    if nr not in ("0", "") and int(nr or 0) > 0:
        print(">>> 193 RADIOS APPEARING — SNATCH IN PROGRESS")
        break

# --- 4) auto-restore 195 ---
for obj, method in disabled:
    rc, out, err = b.run("ubus call '%s' %s '%s' 2>&1 | head -5" % (obj, method, json.dumps({"used": true})), timeout=15)
    print("restored: %s -> %s" % (obj, out.strip()[:120]))
if not disabled:
    print("(nothing to restore — no disable primitive fired)")

rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A4 'e0:1f:2b' | head -10", timeout=25)
print("\n195 after restore:\n" + out.strip())
b.close()
print("DONE")


"""Where did the 195<->Beryl i1905 handshake stop? Full trace read:
[1] ALL i1905d lines mentioning e0:1f:2b (RX 195 frames + Beryl's replies), since 21:48,
    current + rotated logs - classify by type (0x0000/0x0004/0x0007/0x0008/0x0009/0x000c)
[2] Beryl TX 0x0009 WSC frames? (registrar responses)
[3] gl-mesh: WPS / on_pairing / onbd lines
[4] post-22:33-reset state: any fresh 195 searches? i1905d neighbour list now?
[5] enable_wps ubus schema + current wps state (read-only)
Pure read. Decides: fire WSC arm on Beryl, or the joiner-side PBC is the missing trigger."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=60):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(err: %s)" % str(e)[:40]

print("== [1] complete i1905d trace for e0:1f:2b (all types, all logs) ==")
tr = bsh("grep -ah 'e0:1f:2b' /var/log/i1905d.log /tmp/log/i1905d.* 2>/dev/null | tail -60", t=90)
# classify
import re
lines = [l for l in tr.splitlines() if "e0:1f:2b" in l]
by_type = {}
for l in lines:
    m = re.search(r"type: (0x[0-9a-f]+) (\w+)", l)
    direction = "RX" if "RX src" in l else ("TX" if "TX src" in l else "?")
    key = (direction, m.group(1) if m else "?", m.group(2) if m else "?")
    by_type.setdefault(key, 0)
    by_type[key] += 1
print("total e0:1f:2b lines:", len(lines))
for k, v in sorted(by_type.items()):
    print("  %-4s %-6s %-30s x%d" % (k[0], k[1], k[2], v))
print("-- last 10 --")
for l in lines[-10:]:
    print("  ", l[:170])

print("\n== [2] Beryl TX WSC (0x0009) frames - did the registrar ever respond? ==")
print(bsh("grep -ah 'type: 0x0009' /var/log/i1905d.log /tmp/log/i1905d.* 2>/dev/null | tail -8") or "(no 0x0009 WSC frames TXed by Beryl)")
print("-- 0x0008 responses Beryl sent to 195 --")
print(bsh("grep -ah 'TX.*e0:1f:2b.*0x0008' /var/log/i1905d.log /tmp/log/i1905d.* 2>/dev/null | tail -5"))

print("\n== [3] gl-mesh WPS/onboarding verdicts ==")
print(bsh("grep -ahaiE 'wps|pairing|on_pairing|push' /var/log/gl-mesh /tmp/log/gl-mesh.00* 2>/dev/null | grep -aviE 'CALL|RETURN|wait|dm:object' | tail -15") or "(no WPS/pairing lines in gl-mesh)")

print("\n== [4] post-22:33-reset: fresh 195 activity now? ==")
print("i1905d log mtime:", bsh("stat -c '%y' /var/log/i1905d.log 2>/dev/null; date"))
print("-- last 12 i1905d lines --")
print(bsh("tail -12 /var/log/i1905d.log 2>/dev/null | tr -d ' ' | sed 's/info//g'"))
print("-- i1905d eth1 neighbours now --")
print(bsh("ubus call i1905d ifaces 2>/dev/null | grep -aA5 'eth1' | head -8"))

print("\n== [5] Beryl WSC registrar state (read-only) ==")
print("-- enable_wps schema --")
print(bsh("ubus call gl-mesh status 2>/dev/null | python3 -c 'import sys,json; d=json.load(sys.stdin); print(\"wps:\", json.dumps(d.get(\"wps\")))' 2>/dev/null || ubus call gl-mesh status 2>/dev/null | grep -aA4 '\"wps\"' | head -6"))
print("-- gl-mesh status: wps + onbd fields --")
print(bsh("ubus call gl-mesh status 2>/dev/null | head -c 700"))

b.close()
print("\nDONE")

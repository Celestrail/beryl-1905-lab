"""DECISIVE i1905d read for HB710 (22:e1:5d radio / 20:e1:5d dhcp). HB710 is join-looping
(RX counter resets repeatedly, radios never sync). What exact 1905 messages is Beryl pushing at
HB710 and what does HB710 reply, and are there AP_AUTOCONFIG / REJECT / SECURITY / failure lines?
This decides why adoption won't complete - no more blind triggering."""
import os, sys, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
# all i1905d lines touching HB710's 1905 MACs, last ~80 lines
rc, out, err = b.run("grep -aE '22:e1:5d|20:e1:5d' /var/log/i1905d.log | tail -60", timeout=20)
lines = [l for l in out.splitlines() if l.strip()]
print("==== HB710 i1905d lines: %d ====" % len(lines))
# summarize message types by direction
from collections import Counter
c_tx = Counter(); c_rx = Counter()
for l in lines:
    m = re.search(r"(TX|RX) src: ([0-9a-f:]+) dst: ([0-9a-f:]+) type: (0x[0-9a-f]+) (\w+)", l)
    if m:
        (c_tx if m.group(1)=="TX" else c_rx)[m.group(5)] += 1
print("\nBeryl TX -> HB710 (autoconfig pushes):")
for k,v in c_tx.most_common(12):
    print("   %-32s x%d" % (k, v))
print("HB710 RX -> Beryl (replies):")
for k,v in c_rx.most_common(12):
    print("   %-32s x%d" % (k, v))

# explicit reject/security/autoconfig failure lines
print("\n==== reject / security / autoconfig / failure lines ====")
hits = [l for l in lines if re.search(r"reject|refuse|fail|error|security|denied|timeout|unassoc|drop", l, re.I)]
for h in hits[:20]:
    print("  ", h[:160])
if not hits:
    print("   (none - no explicit reject; it's a silent autoconfig stall)")

# the AP_AUTOCONFIG exchange specifically (does Beryl get a RESPONSE back?)
print("\n==== AP_AUTOCONFIG sequence (last 12) ====")
for l in lines:
    if "AP_AUTOCONFIG" in l or "0x0008" in l or "0x0007" in l:
        print("  ", l[:150])
        if len([x for x in lines if "AP_AUTOCONFIG" in x]) > 12: break
b.close()
print("DONE")

import os, sys, json, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

# 1) Beryl's own i1905 TX frame bytes (from the capture json) - the exact i1905 message shape
d = json.load(open(r"e:\backup-j-drive-20261126\novel-writing\capture_beacon_frames.json"))
m = d.get("i1905_mcast", [])
print("== Beryl i1905 mcast frames captured: %d ==" % len(m))
if m:
    hx = m[0][3]
    b = bytes.fromhex(hx)
    print("full frame len=%d" % len(b))
    print("L2 dst=%s src=%s etype=0x%04x" % (b[0:6].hex(':'), b[6:12].hex(':'), int.from_bytes(b[12:14],'big')))
    i1905 = b[14:]
    print("i1905 msg bytes (first 80):")
    print("  ", i1905[:80].hex(' '))
    # i1905.1 header: [ver][type(2)][flags][mid(3)]
    print("  ver=%02x type=0x%04x flags=%02x mid=0x%06x" % (i1905[0], int.from_bytes(i1905[1:3],'big'), i1905[3], int.from_bytes(i1905[4:7],'big') if len(i1905)>=7 else -1))

# 2) how i1905d parses a received i1905 msg -> what makes it register a node
b = BerylSSH()
rc, out, _ = b.run(
    "echo '== i1905d.lua RX handler (lua:776) context =='; "
    "sed -n '760,800p' /usr/sbin/i1905d 2>/dev/null | cat -v | head -60; "
    "echo '== which ethertype does i1905d RX listen on? =='; "
    "grep -anoE '898e|893d|8893|893a|0x89' /usr/sbin/i1905d 2>/dev/null | head; "
    "echo '== i1905 message-type constants =='; "
    "grep -anE 'TYPE_?TOPO|TOPOLOGY|NEIGHBOR|DEVICEINFO|0x0100|0x0200|0x0300|MSG_|msg_type' /usr/sbin/i1905d 2>/dev/null | head -20",
    timeout=40)
print(out if out.strip() else "(empty)")
b.close()
print("DONE")

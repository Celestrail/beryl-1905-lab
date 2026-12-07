import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def run(name, cmd, t=50):
    rc, out, err = b.run(cmd, timeout=t)
    print("==== %s ====" % name)
    print(out if out.strip() else "(empty)")
    if err.strip(): print("ERR:", err[:200])
    print()

run("[1] rotated i1905d logs 20:04-20:05 window: did Beryl RX the SEARCH?",
    "grep -a '2026/12/05 20:0[4-5]' /tmp/log/i1905d.log.0* /var/log/i1905d.log 2>/dev/null | grep -a 'RX' | grep -aiE 'ac:8f:a9|e0:1f:2b' | tail -10")
run("[2] any RX/parse/drop of those MACs in recent rotated files",
    "for f in $(ls -t /tmp/log/i1905d.log.0* 2>/dev/null | head -4); do echo \"== $f ==\"; grep -aE 'MAC_17|MAC_24' \"$f\" | tail -4; done")
run("[3] nft known_al_macs set membership + bridge filter rules",
    "nft list table bridge ieee1905 2>/dev/null | head -40")
run("[4] current log: what happened MAC_38 (any RX at all?)",
    "grep -aE '2026/12/05 20:0[45]' /var/log/i1905d.log | grep -a 'RX' | tail -8; echo '---'; grep -aE '2026/12/05 20:0[45]' /var/log/i1905d.log | grep -aiE 'drop|reject|denied' | tail -5")
b.close()
print("DONE")



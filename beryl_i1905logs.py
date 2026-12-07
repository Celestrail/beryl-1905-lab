"""Bounded dig: i1905d logs for 193, full conn_map (radio MACs .8a/.8e of 193?), vendor strings in i1905d.
Goal: find WHY 193's AP enrollment stalls + whether Beryl can announce a nokia/BSGS root code."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH

b = BerylSSH()
def run(label, cmd, timeout=30):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s ====" % label)
    print(out.strip()[:1500] or "(empty)")
    print()

# 1) locate i1905d logs + start script
run("i1905d files", "ls /opt/prplmesh/bin/ 2>/dev/null; "
    "cat /etc/init.d/i1905d 2>/dev/null | grep -E 'i1905d|log' | head -10")

# 2) i1905d log content about 193 (search likely log paths, bounded)
run("i1905d log: 193 refs",
    "for f in /var/log/i1905d* /var/log/prplmesh* /var/log/messages; do [ -f \"$f\" ] && { echo \"--- $f ---\"; grep -aiE 'ac8fa9|ac:8f:a9|agent' \"$f\" 2>/dev/null | tail -15; }; done")

# 3) full conn_map, unfiltered - look for 193's radio MACs (.8a/.8e suffix on ac:8f:a9:fa:82)
run("full conn_map (193 radios?)",
    "/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -iE 'ac:8f:a9|e0:1f:2b|RADIO' | head -30")

# 4) vendor strings in i1905d binary (bounded - opt dir only)
run("i1905d vendor strings",
    "strings /opt/prplmesh/bin/i1905d 2>/dev/null | grep -iE 'bsgs|nokia|alcl|vendor|rgw|csp' | head -20")
run("prplmesh lib vendor strings",
    "ls /opt/prplmesh/lib 2>/dev/null | head; "
    "strings /opt/prplmesh/lib/*.so 2>/dev/null | grep -iE 'bsgs|nokia|vendor_code|meshcode' | head -20")

# 5) i1905d UCI options beyond what we've seen
run("i1905d full uci", "uci show i1905d 2>/dev/null | head -30; "
    "uci show prplmesh | grep -viE 'ssid|passphrase|prekey' | head -40")

b.close()
print("DONE")

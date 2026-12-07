"""Beryl-side WATCH for the two-phase 193 test.

PHASE 1 (adoption): 193 demoted off self-ROOT + cabled to Beryl br-lan -> does it
   emit 0x0007 AP_AUTOCONFIGURATION_SEARCH? Beryl 0x0008? -> 3rd conn_map node +
   3rd wpslist entry under 'Jim'.
PHASE 2 (Ethernet backhaul failover): 193's Ethernet uplink to Beryl is pulled ->
   does i1905d 'restore backhaul BSS access' / bml isWiFiBH flip Ethernet->Wi-Fi,
   or 193's backhaul re-route to the mesh Wi-Fi BSS?

This script runs one ~5min window: continuously tails i1905d.log (deduped),
periodically re-dumps conn_map + wpslist + agent-count, and greps i1905d for
backhaul/bsta/reconcile-wifi-backhaul/0x0007/0x0008/B2B28282. Everything
timestamped to beryl_193_watch.log.
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
LOG = open(os.path.join(os.getcwd(), "beryl_193_watch.log"), "w", buffering=1)

def out(m):
    line = time.strftime("%H:%M:%S") + " " + m
    print(line)
    LOG.write(line + "\n")

def r1(c, t=25):
    rc, o, e = b.run(c, t)
    return (o or "").strip()

def dump_state(tag):
    out("--- state[%s] ---" % tag)
    out("agents: " + r1("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | tr -d '\\n' | grep -o 'Agents connected[^}]*' | head -1"))
    out("conn_map devices:")
    out(r1("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -E 'Device\\[|RADIO\\[1|LinkType|name:' | head -30"))
    out("wpslist:")
    out(r1("/opt/prplmesh/bin/prplmesh_cli -c wpslist 2>/dev/null | head -12"))
    out("193 in i1905d? -> " + (r1("grep -aiE 'B2B28282|ac8fa9fa8261' /var/log/i1905d.log 2>/dev/null | tail -3") or "(none)"))

out("WATCH START (5 min)")
dump_state("baseline")

seen = set()
DUR = 300
end = time.time() + DUR
last_state = time.time()
while time.time() < end:
    now = time.time()
    # continuous i1905d tail, dedup new lines
    tail = r1("tail -n 40 /var/log/i1905d.log 2>/dev/null", 20)
    for ln in tail.splitlines():
        if ln.strip() and ln not in seen:
            seen.add(ln)
            # only surface lines that matter
            if any(k in ln for k in ("0x0007", "0x0008", "autoconfig", "B2B28282",
                                     "ac8fa9fa8261", "onboard", "new_join",
                                     "backhaul", "bsta", "reconcile_wifi_backhaul",
                                     "restore backhaul BSS", "set_backhaul_bss",
                                     "Wi-Fi", "Ethernet", "roam")):
                out("i1905d: " + ln.strip())
    if now - last_state > 45:
        last_state = now
        dump_state("t+%ds" % int(now - (end - DUR)))
    time.sleep(4)

out("=== FINAL ===")
dump_state("final")
out("193 1905 evidence in window:")
out(r1("grep -aiE 'B2B28282|ac8fa9fa8261' /var/log/i1905d.log 2>/dev/null | tail -8") or "(none)")
out("backhaul/failover evidence:")
out(r1("grep -aiE 'backhaul|bsta|reconcile_wifi|restore backhaul|set_backhaul_bss' /var/log/i1905d.log 2>/dev/null | tail -12") or "(none)")
out("WATCH END")

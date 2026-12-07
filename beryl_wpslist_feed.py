import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def run(name, cmd, t=40):
    rc, out, err = b.run(cmd, timeout=t)
    print("==== %s ====" % name)
    print(out if out.strip() else "(empty)")
    if err.strip(): print("ERR:", err[:200])
    print()

run("[1] did i1905d learn the 2 beacon MACs as neighbors? (nft AL set)",
    "nft list sets 2>/dev/null | grep -iE '1905|al|neighbor' | head; "
    "echo '--- explicit ---'; nft list table inet i1905 2>/dev/null | grep -iE 'ac:8f|e0:1f|known' ; "
    "echo '--- via i1905d log learn_neighbor ---'; grep -aiE 'learn_neighbor|known_al|nft|add.*al_mac' /var/log/i1905d.log | tail -6")
run("[2] which RX CMDU types actually feed wpslist / onboarding?",
    "grep -aoE 'M1|M2|M3|ASSOCIATION|onboard|WSC|wps.*list|wpslist|joiner|JOIN' /usr/sbin/i1905d 2>/dev/null | sort | uniq -c | sort -rn | head -20")
run("[3] the i1905 msg_type values this build recognizes (for M1 shape)",
    "grep -anE 'CMDU_TYPE_|ASSOCIATION_REQUEST|0x0001|0x0002|association|topology|TOPOLOGY' /usr/sbin/i1905d 2>/dev/null | grep -aiE 'cmdu|type|assoc|topo' | head -25")
run("[4] is there a distinct i1905 association/onboard message I should emit (vs topology_disc)?",
    "strings /usr/sbin/i1905d | grep -aiE 'ASSOCIATION|ONBOARD|M1|JOIN|WPS' | sort -u | head -25")
b.close()
print("DONE")

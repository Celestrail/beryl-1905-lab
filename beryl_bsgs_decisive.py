"""DECISIVE: does Beryl itself transmit 0b:01:97 (BSGS) 1905 vendor frames?
Capture Beryl's OWN 1905 frames on eth1, hexdump, test for BSGS OUI + 193 MAC + shared hash.
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def run(l,c,t=45):
    rc,out,err=b.run(c,timeout=t)
    print("==== %s ====" % l); print(out.strip()[:2000] or "(empty)"); print(); return out

# Beryl's OWN 1905 frames (src=Beryl MAC) on the physical port, hex, 15s
out = run("Beryl's own 1905 vendor frames (15s, hex)",
    "timeout 15 tcpdump -i eth1 -e -s 300 -X 'ether proto 0x893a and ether src MAC_09' 2>/dev/null | grep -A2 -iE '0004|0b01|97 94|ac8fa9' | head -60")

# targeted: any Beryl 1905 frame containing the BSGS OUI 0b 01 97
out2 = run("Beryl frames containing BSGS OUI 0b0197",
    "timeout 15 tcpdump -i eth1 -s 300 -X 'ether proto 0x893a and ether src MAC_09' 2>/dev/null | grep -iE '0b 01 97|0b0197' | head -20")

# and containing 193's MAC (Beryl addressing 193 with a BSGS claim)
run("Beryl frames naming 193 MAC",
    "timeout 15 tcpdump -i eth1 -s 300 -X 'ether proto 0x893a and ether src MAC_09' 2>/dev/null | grep -iE 'ac 8f a9 fa 82 61|ac8fa9fa8261' | head -20")

b.close()
print("INTERPRETATION:")
print(" * If Beryl's frames contain 0b0197 (BSGS OUI): Beryl ALREADY speaks BSGS -> 'announce root as nokia' exists;")
print("   the blocker is only 193's own OnboardStatus=ROOT; flipping 193 out of root is the last step.")
print(" * If Beryl's frames are GENERIC (no 0b0197): Beryl has NO BSGS root-announce code -> your 'code missing' is real;")
print("   only a BSGS-provisioned root opens 193, and a blank PC MAC cannot forge BSGS security (so spoof was dropped).")
print("DONE")


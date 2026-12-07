"""Extract Beryl's on-wire BSGS/EasyMesh serial (what to type into 193's onboarding form):
 1) any serial in Beryl's i1905d/GL config
 2) live capture of Beryl's 1905 control frames (89-3a) on eth1 - hex+ascii dump -
    pull every ALCLxxx / long-ASCII / serial-like string from Beryl's OWN vendor frames
 3) gl-mesh get_status via ubus (agent serials as GL sees them)"""
import os, sys, re, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
rc, out, _ = b.run("uci show i1905d 2>/dev/null | head -30; grep -riE 'alcl|serial' /etc/i1905d* /etc/config/i1905d* 2>/dev/null | head -10", timeout=25)
print("==== i1905d config serial refs ====")
print(out.strip() or "(none in config)")

rc, out, _ = b.run("timeout 12 tcpdump -i eth1 -s 300 -X -c 80 'ether proto 0x89-3a' 2>/dev/null", timeout=40)
dump = out
print("\n==== 1905 capture on eth1: %d bytes ====" % len(dump))
# every ALCL string anywhere
alc = sorted(set(re.findall(r"ALCL[A-Za-z0-9]{4,16}", dump)))
print("ALCL strings seen:", alc or "(none)")
# serial-like: 12-16 char alphanumeric runs in ascii columns (exclude tcpdump noise words)
cands = set(re.findall(r"[A-Z0-9]{12,16}", dump))
noise = {"0180C2000013","ETHER","FRAME","PACKET"}
cands = [c for c in sorted(cands) if c not in noise]
print("candidate serial-ish runs:", cands[:20])
# show the Beryl-side vendor frame context: lines containing 0b0197 (Beryl BSGS OUI) or 0b001a
lines = dump.splitlines()
show = 0
for i, ln in enumerate(lines):
    if "0b0197" in ln or "0b001a" in ln:
        for j in range(max(0,i-1), min(len(lines), i+3)):
            print(lines[j])
        print("---")
        show += 1
        if show > 6:
            break

rc, out, _ = b.run("ubus call gl-mesh get_status 2>/dev/null | head -c 1500", timeout=20)
print("\n==== gl-mesh ubus get_status ====")
print(out.strip() or "(empty)")
b.close()
print("\nDONE")

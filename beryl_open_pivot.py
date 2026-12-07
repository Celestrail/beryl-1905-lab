"""Recon for the open-source pivot:
 [A] Beryl arch (can we run a standalone prplmesh i1905d / patch the GL Lua gate?).
 [B] open prplMesh: how the controller handles AP-autoconfiguration + WSC association (the UNGATED
     join) - the exact message sequence + any config knob that admits a joiner without a whitelist.
 [C] is there a simpler GL knob: a uci option that flips direct_candidate_allowed / admits factory_macs?"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def bsh(cmd, t=50):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [A] Beryl arch + i1905d binary ==")
print(bsh("uname -a; echo '--- cpuinfo ---'; grep -aiE 'machine|model name|cpu|endian' /proc/cpuinfo 2>/dev/null | head -8; "
          "echo '--- i1905d file type ---'; file /usr/sbin/i1905d 2>/dev/null; head -c 64 /usr/sbin/i1905d 2>/dev/null | od -An -c | head -3; "
          "echo '--- any mips/arm gcc toolchain on box? ---'; which gcc cc 2>/dev/null; ls /usr/bin/*gcc* /opt/*toolchain* 2>/dev/null | head"))

print("== [C] any uci/features knob that flips direct_candidate_allowed or admits factory_macs ==")
print(bsh("grep -raoiE \"direct_candidate_allowed[^\\n]{0,40}|set_direct_candidate[a-z_]*|admit_[a-z_]*|allow_direct[a-z_]*|preconfig[a-z_]*\" "
          "/usr/local/lib/lua/5.4/gl/mesh/features.lua /usr/local/lib/lua/5.4/gl/mesh/controller.lua 2>/dev/null | sort -u | head -20; "
          "echo '--- features.lua: what reads a uci/flag into direct_candidate_allowed ---'; "
          "grep -anoE \"[a-z_]{2,30} ?= ?[a-z_.\\[\\]0-9]{2,40}\" /usr/local/lib/lua/5.4/gl/mesh/features.lua 2>/dev/null | grep -aiE 'direct|admit|allow|candidat|preconfig|factory' | head -20"))
b.close()

# [B] open prplMesh onboarding flow (local, cloned)
print("\n== [B] open prplMesh: AP-autoconfiguration / WSC association flow ==")
root = os.path.join(os.getcwd(), "_prplmesh")
import subprocess, re
def grepfiles(pattern, globs=("*.cpp","*.h"), limit=30):
    hits = []
    for g in globs:
        r = subprocess.run(["grep","-rliE",pattern,g], cwd=root, capture_output=True, text=True)
        hits += [l for l in r.stdout.splitlines() if l.strip()]
    seen=[]
    for h in hits:
        if h not in seen: seen.append(h)
    return seen[:limit]

for label, pat in [
    ("AP_AUTOCONFIGURATION msg handling", "AP_AUTOCONFIGURATION|ap_autoconfig|autoconfig_wsc"),
    ("WSC M1/M2/M3 association build", "WSC_ASSOC|wsc_associat|M1|M2|M3"),
    ("i1905d onboarding trigger (no whitelist)", "onboarding|node_add|add_nodes|NODE_ADD"),
]:
    print("\n-- %s --" % label)
    for f in grepfiles(pat):
        print("   ", f)
print("\nDONE")

"""From local beacon2_main.js (== live main.js): find setBridgemodeinfo + deep-factory CALL SITES
and the workMode enum, so we know the exact payload to POST. No guessing.
"""
import os, re
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "beacon2_main.js"),
          encoding="utf-8", errors="replace").read()
print("bundle:", len(src))

def show(label, pattern, before=250, after=350, limit=6):
    print("\n########## %s ##########" % label)
    n = 0
    for m in re.finditer(pattern, src):
        print("---- @%d ----" % m.start())
        print(src[max(0, m.start()-before):m.end()+after].replace("\n", " ")[: (before + after)])
        n += 1
        if n >= limit:
            break
    if n == 0:
        print("(no match)")

# 1) all refs to the mode setter (any call)
show("setBridgemodeinfo (all refs)", r"setBridgemodeinfo")

# 2) workMode literal values used in the UI
show("workMode literals", r"workMode\s*[:=]\s*[\"'][A-Za-z_]+")

# 3) bridge/client mode enums
for kw in ["AP_CLIENT", "APClient", "AP_Client", "client_mode", "CLIENT_MODE", "repeater", "REPEATER", "ap_client", "WDS", "EasyMesh", "easymesh"]:
    ms = [m.start() for m in re.finditer(kw, src)]
    if ms:
        s = ms[0]
        print("\n== %s (%d) =:" % (kw, len(ms)))
        print(src[max(0, s-120):s+180].replace("\n", " ")[:280])

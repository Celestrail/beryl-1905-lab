"""Find CALL SITES of doDeepFactoryReset / doFactoryDefault (what payload P the UI passes)."""
import os, re
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "beacon2_main.js"),
          encoding="utf-8", errors="replace").read()

for name in ["doDeepFactoryReset(", "doFactoryDefault("]:
    ms = [m.start() for m in re.finditer(re.escape(name), src)]
    print("==== %s : %d occurrences ====" % (name, len(ms)))
    for s in ms:
        ctx = src[max(0, s-350):s+350].replace("\n", " ")
        print(ctx[:700])
        print("-----")
    print()

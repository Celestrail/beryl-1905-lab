"""Full i1905d conn_map (are 193's radios synced?) + grep live chunks for OnboardStatus setter / v_glb payload."""
import sys, os, re, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH

b = BerylSSH()
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null", timeout=25)
print("=== FULL conn_map ===")
print(out.strip() or "(none)")
b.close()

# how the UI reads/writes OnboardStatus + v_glb
base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "chunks")
pat = re.compile(r"OnboardStatus|v_glb|ntwtopo|set_root_info|rootInfo", re.I)
for f in glob.glob(os.path.join(base, "*.js")) + [os.path.join(os.path.dirname(os.path.abspath(__file__)), "beacon2_main.js")]:
    src = open(f, encoding="utf-8", errors="replace").read()
    hits = []
    for m in pat.finditer(src):
        hits.append(src[max(0, m.start()-200):m.end()+250].replace("\n", " "))
    if hits:
        print("\n=== %s : %d hits ===" % (os.path.basename(f), len(hits)))
        for h in hits[:4]:
            print(h[:420])
            print("---")

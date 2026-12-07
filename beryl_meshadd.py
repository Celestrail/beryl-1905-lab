"""Find mesh_web_app.cgi?add caller + payload in live chunks/main (beacon add to Nokia mesh)."""
import os, re, glob
base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "chunks")
files = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "beacon2_main.js")] + glob.glob(os.path.join(base, "*.js"))
for f in files:
    src = open(f, encoding="utf-8", errors="replace").read()
    nm = os.path.basename(f)
    hits = 0
    for m in re.finditer(r"set_mesh_info|addMeshInfo|setMeshInfo|mesh_web_app", src):
        hits += 1
    if hits:
        print("==== %s: %d hits ====" % (nm, hits))
        for m in list(re.finditer(r"(set_mesh_info|addMeshInfo|setMeshInfo)\(", src))[:6]:
            print("---- caller @%d ----" % m.start())
            print(src[max(0, m.start()-450):m.end()+550].replace("\n", " ")[:1000])
            print()

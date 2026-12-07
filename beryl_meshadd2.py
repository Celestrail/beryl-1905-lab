"""Find .setMeshInfo( call sites with payloads + getNeighApInfo usage (the 'find beacons' scan)."""
import os, re, glob
base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "chunks")
files = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "beacon2_main.js")] + glob.glob(os.path.join(base, "*.js"))
for f in files:
    src = open(f, encoding="utf-8", errors="replace").read()
    nm = os.path.basename(f)
    for m in re.finditer(r"\.setMeshInfo\(", src):
        print("==== %s setMeshInfo call @%d ====" % (nm, m.start()))
        print(src[max(0, m.start()-700):m.end()+400].replace("\n", " ")[:1050])
        print()
    for m in re.finditer(r"getNeighApInfo\(", src):
        print("==== %s getNeighApInfo call @%d ====" % (nm, m.start()))
        print(src[max(0, m.start()-400):m.end()+300].replace("\n", " ")[:650])
        print()

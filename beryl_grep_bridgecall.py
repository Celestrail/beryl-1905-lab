"""Find how chunk 255 calls setBridgemodeinfo + workMode enum values (AP_Bridge etc.)."""
import os, re, glob

base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "chunks")
files = glob.glob(os.path.join(base, "*.js"))
hits = []
workmodes = set()
for f in files:
    src = open(f, encoding="utf-8", errors="replace").read()
    nm = os.path.basename(f)
    for m in re.finditer(r"\.setBridgemodeinfo\(", src):
        print("---- %s @%d ----" % (nm, m.start()))
        print(src[max(0, m.start()-500):m.end()+400].replace("\n", " ")[:900])
        print()
        hits.append((nm, m.start()))
    for m in re.finditer(r'\b(CFG|AP_Bridge|AP_Client|AP_CLIENT|RGW|STA|WDS_BRIDGE|BRIDGE_MODE)\b', src):
        workmodes.add(m.group(1))
print("workMode-like literals:", sorted(workmodes))

# also: how the UI reads/writes bridge mode value (bridgeMode form control)
for f in files:
    src = open(f, encoding="utf-8", errors="replace").read()
    nm = os.path.basename(f)
    for m in re.finditer(r"bridgeMode\.(setValue|patchValue|control)\(", src):
        print("\n---- %s bridgeMode control @%d ----" % (nm, m.start()))
        print(src[max(0, m.start()-400):m.end()+400].replace("\n", " ")[:800])

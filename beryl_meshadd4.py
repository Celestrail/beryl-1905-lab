"""Find how the UI fires setMeshInfo (request(this,'setMeshInfo', 'serialNumber=...') style)."""
import os, re, glob
base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "chunks")
files = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "beacon2_main.js")] + glob.glob(os.path.join(base, "*.js"))
for f in files:
    src = open(f, encoding="utf-8", errors="replace").read()
    nm = os.path.basename(f)
    for m in re.finditer(r'setMeshInfo["\']|SET_MESH_INFO|request\(this,"setMeshInfo"', src):
        print("== %s @%d ==" % (nm, m.start()))
        print(src[max(0, m.start()-300):m.end()+500].replace("\n", " ")[:750])
        print()
    # also look for the serialNumber string building: 'serialNumber=' or 'sn='
    for m in re.finditer(r'[\"\'\s](serialNumber|sn|beaconSerial)=', src):
        print("== %s payload-key @%d ==" % (nm, m.start()))
        print(src[max(0, m.start()-250):m.end()+250].replace("\n", " ")[:450])
        print()

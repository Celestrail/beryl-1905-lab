"""Exact CGI names for mesh endpoints + setMeshInfo caller payload in chunks."""
import os, re, glob
base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "chunks")
files = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "beacon2_main.js")] + glob.glob(os.path.join(base, "*.js"))

# 1) URL map entries for the mesh/neigh AP endpoints
m1 = None
for f in files:
    src = open(f, encoding="utf-8", errors="replace").read()
    for m in re.finditer(r"(get_neigh_ap_info|get_mesh_info|set_mesh_info|delete_mesh_ap_info|get_radio_access_status_fwa_gw)\s*:\s*\"([^\"]+)\"", src):
        m1 = f
        print("%s -> %s" % (m.group(1), m.group(2)))
    for m in re.finditer(r"neigh[a-z_]*\.cgi|mesh[a-z_]*\.cgi|scan[a-z_]*\.cgi", src, re.I):
        print("ref:", m.group(0))

print("\n--- setMeshInfo caller (payload build) ---")
for f in files:
    src = open(f, encoding="utf-8", errors="replace").read()
    nm = os.path.basename(f)
    for m in re.finditer(r"setMeshInfo\(|addBeacon|mesh_web_app\.cgi\?add|beaconNumber|BeaconNumber", src):
        print("== %s @%d ==" % (nm, m.start()))
        print(src[max(0, m.start()-350):m.end()+450].replace("\n", " ")[:800])
        print()
        if sum(1 for _ in re.finditer(r"setMeshInfo\(", src)) > 0 and "caller" in nm.lower():
            break

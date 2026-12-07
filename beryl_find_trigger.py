"""Find 193's join/client-mode trigger from the capabilities dump + live probe."""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "capabilities.json")))

# Flatten every cgi/endpoint string in the dump
blobs = json.dumps(d, indent=0).split("\n")
hits = set()
for line in blobs:
    for m in re.findall(r'["\']([A-Za-z0-9_./?&=+-]+\.cgi[^"\']*)["\']', line):
        hits.add(m)
    for m in re.findall(r'["\']([A-Za-z0-9_./?&=+-]+)(["\'])', line):
        h = m[0]
        if re.search(r'onboard|join|mesh|client|wds|repeater|1905|agent|peer|scan|setWork|set_wl|workmode|work_mode', h, re.I) and len(h) > 6:
            hits.add(h)

print("=== endpoint-ish candidates ===")
for h in sorted(hits):
    if re.search(r'onboard|join|mesh|client|wds|repeater|1905|agent|peer|scan|workmode|work_mode|setWork|whw_|factory|reset|restore', h, re.I):
        print(" ", h)

# Also dump section names that sound relevant
print("\n=== section keys ===")
for k, v in d.items():
    if isinstance(v, (list, dict)) and re.search(r'mesh|onboard|join|client|repeater|1905|topology|peer', k, re.I):
        print("  section:", k, "items:", len(v))

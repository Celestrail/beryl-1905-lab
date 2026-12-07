"""Find the endpoint that flips 193 from ROOT to joinable/agent mode."""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "capabilities.json")))

auth = d.get("authorizedcgi", [])
if isinstance(auth, dict):
    auth = [x for v in auth.values() for x in (v if isinstance(v, list) else [v])]
# flatten any nesting of cgi names
names = []
def walk(x):
    if isinstance(x, str):
        names.append(x)
    elif isinstance(x, list):
        for i in x: walk(i)
    elif isinstance(x, dict):
        for i in x.values(): walk(i)
walk(d)

pat = re.compile(r'onboard|join|agent|client|root|rgw|set_?mode|workmode|work_mode|role|peer|become|transition|scan|beacon_add|1905', re.I)
seen = set()
print("=== all cgi-ish strings matching role/mode/join keywords ===")
for n in names:
    if pat.search(n) and ("cgi" in n.lower() or "?" in n or n.lower().startswith("whw") or "web_app" in n.lower()):
        if n not in seen:
            seen.add(n)
            print(" ", n)

print("\n=== raw 'whw_beacon_mode' family ===")
for n in sorted(seen):
    if "whw_beacon_mode" in n or "mode_app" in n:
        print(" ", n)

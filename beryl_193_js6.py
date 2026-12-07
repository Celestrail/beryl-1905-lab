"""Find the setBridgemodeinfo CALLER (the payload P it builds) + the workMode enum
values (RGW vs agent). Print exact field name + value so I can POST the right JSON."""
import os, sys, json, time, re
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
host, user, pw = "192.168.18.1", "admin", os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

def fresh():
    for _ in range(3):
        n = Beacon2(host, user, pw)
        try:
            if n.login():
                return n
        except Exception:
            pass
        time.sleep(3)
    return None

n = fresh()
js = None
for _ in range(5):
    try:
        r = n.s.get(n.base + "/web_whw/main.d55f48477b4a6570.js", timeout=30)
        if r.status_code == 200:
            js = r.text; break
    except Exception:
        time.sleep(4); n = fresh()
if not js:
    print("bundle not fetched"); sys.exit(1)

# 1) caller(s) that invoke setBridgemodeinfo(...) - print the argument
print("==== .setBridgemodeinfo( call sites ====")
for m in re.finditer(r"\.setBridgemodeinfo\(([^)]*)\)", js):
    i = m.start()
    print("  args:", m.group(1)[:120])
    print("  ctx :", js[max(0,i-300):i+200].replace("\n"," ")[:500])
    print()

# 2) find the component that builds the payload: search 'workMode' object literals / assignments
print("==== workMode payload-building sites ====")
c = 0
for m in re.finditer(r"workMode", js):
    i = m.start()
    seg = js[max(0,i-200):i+200].replace("\n"," ")
    # only show ones that look like building a value (assignment, literal, or near bridge)
    if re.search(r"workMode\s*[:=]", seg) or "bridge" in seg.lower():
        print("  ...%s..." % seg[:380])
        c += 1
        if c >= 12:
            break
if c == 0:
    print("  (only the _1 class field; payload built elsewhere)")

# 3) mode enum values - short quoted literals that are mode names
print("\n==== candidate mode-value literals ====")
for lit in ['"RGW"','RGW','"AP"','AP_MODE','"AGENT"','"ROOT"','"MESH"','"BSS"','"STA"','"BRIDGE"','"CLIENT"']:
    mm = [x.start() for x in re.finditer(re.escape(lit), js)]
    if mm:
        i = mm[0]
        print("  %-10s x%d  first ctx: %s" % (lit, len(mm), js[max(0,i-90):i+90].replace("\n"," ")[:180]))
print("DONE")


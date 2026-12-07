"""Find how the Beacon UI calls the mode setter + what mode values exist."""
import os, re

path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "beacon2_main.js")
src = open(path, encoding="utf-8", errors="replace").read()
print("bundle size:", len(src))

# 1) every occurrence of the mode setter, with context
pat = re.compile(r"whw_beacon_mode_app_web_app[^\"']*")
seen = set()
for m in re.finditer(r"whw_beacon_mode_app", src):
    ctx = src[max(0, m.start()-260):m.end()+260]
    key = ctx.strip()[:120]
    if key in seen:
        continue
    seen.add(key)
    print("\n---- context ----")
    print(ctx.replace("\n", " ")[:520])
    if len(seen) >= 8:
        break

# 2) workMode enum values used anywhere in the bundle
vals = set()
for m in re.finditer(r"workMode[\"']?\s*[:=]\s*[\"']([A-Za-z0-9_]+)", src):
    vals.add(m.group(1))
print("\nworkMode values found:", sorted(vals))

# 3) any literal mode-name constants
for name in ["AP_CLIENT", "APBridge", "AP_BRIDGE", "AP_Bridge", "CLIENT", "RGW", "STA", "WDS", "BRIDGE"]:
    hits = [m.start() for m in re.finditer(name, src)]
    if hits:
        print("%s: %d hits; first ctx: %s" % (name, len(hits), src[hits[0]-120:hits[0]+160].replace("\n", " ")[:250]))

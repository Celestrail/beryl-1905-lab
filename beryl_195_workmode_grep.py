"""Grep the 195 JS bundle (already downloaded) for the workmode enum +
setBridgemodeinfo payload shape. Pure-local, no network."""
import re, glob, os

js = ""
found = []
for f in glob.glob("_195*.js*") + glob.glob("*195*.js*"):
    if os.path.isfile(f):
        js += open(f, encoding="utf-8", errors="replace").read()
        found.append(f)
print("bundle files:", found)
print("total bytes:", len(js))
if not js:
    print("(no 195 bundle found - will fall back to L1 login)")
    import sys; sys.exit(0)

print("\n== setBridgemodeinfo call sites ==")
for m in re.finditer(r'setBridgemodeinfo[^;]{0,250}', js):
    print(" ", m.group()[:250].replace("\n", " "))

print("\n== setWorkMode call sites ==")
for m in re.finditer(r'setWorkMode[^;]{0,250}', js):
    print(" ", m.group()[:250].replace("\n", " "))

print("\n== workMode enum literals ==")
seen = set()
for m in re.finditer(r'workMode.{0,8}[:=]\s*["\x27]([^"\x27]{1,40})["\x27]', js):
    v = m.group(1)
    if v not in seen:
        seen.add(v)
        print("  workMode = ", v)

print("\n== mode literals (AP_Bridge / REPEATER / RGW / BRIDGE) ==")
for pat in ["AP_Bridge", "AP_BRIDGE", "REPEATER", "RGW", "BRIDGE"]:
    hits = [m.start() for m in re.finditer(re.escape(pat), js)]
    if hits:
        for h in hits[:4]:
            print("  %s @%d: ...%s..." % (pat, h, js[max(0, h-50):h+70].replace("\n", " ").replace("\r", "")))

print("\n== brEnable / bridge-mode payload keys ==")
for pat in ["brEnable", "br_enable", "bridgeMode", "bridge_mode", "onboard", "onboarding"]:
    hits = [m.start() for m in re.finditer(pat, js)]
    if hits:
        for h in hits[:3]:
            print("  %s @%d: ...%s..." % (pat, h, js[max(0, h-40):h+80].replace("\n", " ").replace("\r", "")))

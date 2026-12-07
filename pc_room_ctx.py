import os, re, glob
pub = os.path.join(os.getcwd(), "nokia_apk", "assets", "public")
files = glob.glob(os.path.join(pub, "*.js"))
def find(needle, w=900, limit=2, which="first"):
    for f in files:
        txt = open(f, encoding="utf-8", errors="replace").read()
        ms = list(re.finditer(re.escape(needle), txt))
        for m in ms[:limit]:
            print("  [%s @ %d]" % (os.path.basename(f), m.start()))
            print("  " + txt[m.start():m.start()+w].replace("\n", " "))
            print("  " + "=" * 50)
        if ms:
            return
    print("  (not found: %s)" % needle)

print("### A) getRelativeUrl map: dns_check + devcap entries")
for f in files:
    txt = open(f, encoding="utf-8", errors="replace").read()
    m = re.search(r'"?dns_check"?\s*:\s*"([^"]+)"', txt)
    if m:
        print("  dns_check ->", m.group(1), "in", os.path.basename(f))
    for pat in ('"dev_cap', 'get_devmap_cap'):
        m2 = re.search(pat + r'[a-z_"]*\s*:\s*"([^"]+)"', txt)
        if m2:
            print("  ", pat, "->", m2.group(1), "in", os.path.basename(f)); break
print()
print("### B) checkMeshStatus FULL")
find("checkMeshStatus(){", 900, 1)
print("### C) isGoogleOPID")
find("isGoogleOPID(", 500, 2)
print("### D) FORCE_SWITCH_TO_LOCAL assignments")
find("FORCE_SWITCH_TO_LOCAL=", 400, 4)

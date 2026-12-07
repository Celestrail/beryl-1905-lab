"""Find the COMPLETE setBridgemodeinfo payload (from my 193-success + bundle), fire the
corrected 195 demotion, re-arm Beryl registrar, then watch the OOB search window."""
import os, sys, json, time, re, glob
sys.path.insert(0, os.getcwd())

# ---------- local: recover payload shape ----------
print("== [0] local payload recovery ==")
# A) my 193 success scripts: any setWorkMode/brEnable that returned result:0?
cand = []
for f in glob.glob("*.py") + glob.glob("*.sh"):
    try:
        t = open(f, encoding="utf-8", errors="replace").read()
    except Exception:
        continue
    for m in re.finditer(r'.{0,120}(brEnable|setBridgemodeinfo|setWorkMode|whw_beacon_mode).{0,160}', t):
        frag = re.sub(r'\s+', ' ', m.group(0)).strip()
        if 'result' in frag or 'json.dumps' in frag or 'brEnable' in frag:
            cand.append((f, frag[:260]))
for f, frag in cand[:14]:
    print("  %s:\n    %s" % (f, frag))

# B) bundle: full brEnable payload construction (the block @149584 had all the keys)
js = ""
for f in glob.glob("_195_main*.js.js"):
    js += open(f, encoding="utf-8", errors="replace").read()
print("\n-- bundle: the full setBridgemodeinfo model build (brEnable context) --")
i = js.find("brEnable=this.IS_AP_BRIDGE_MODE")
if i > 0:
    print(js[i-350:i+450].replace("\n", " ")[:800])

# C) bundle: what are the valid connection-mode values? search for the enum near setBridgemodeinfo
for m in re.finditer(r'has_connection_mode[^\n]{0,80}', js[:2000000]):
    print("  mode-ref:", m.group(0)[:110])
print("\nDONE-LOCAL")

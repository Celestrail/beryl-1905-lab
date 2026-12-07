"""Grounded: (a) exact onboarding/announce/join CGI from local bundle, (b) 193 live onboarding state via PC.
NO fire yet - read first so the next action is the real 'nokia announce'.
"""
import os, re, json
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# (a) bundle: find onboarding / scan / join / announce / network-code cgi + the 'join this root' flow
base = os.path.dirname(os.path.abspath(__file__))
blobs = []
for fn in ["beacon2_main.js"]:
    blobs.append(open(os.path.join(base, fn), encoding="utf-8", errors="replace").read())
for f in os.listdir(os.path.join(base, "out", "chunks")):
    blobs.append(open(os.path.join(base, "out", "chunks", f), encoding="utf-8", errors="replace").read())
src = "\n".join(blobs)

print("===== (a) onboarding/announce/join keys in bundle =====")
keys = ["onboardingStatus","scanButton","onboarding_status","onboard","announce","networkCode","meshCode","bsgsCode","bsgs","EasyMesh","easymesh","joinNetwork","join_network","network_code","setNetworkCode","joinRoot","provision"]
for k in keys:
    ms=[m.start() for m in re.finditer(re.escape(k), src, re.I)]
    if ms:
        s=ms[0]
        print("  %s (%d): %s" % (k, len(ms), src[max(0,s-70):s+120].replace("\n"," ")[:190]))

# cgi names that carry onboarding / scan / join
print("\n-- cgi refs --")
for m in re.finditer(r'[a-z_]*\.cgi\??[a-z_]*', src):
    c=m.group(0)
    if re.search(r'onboard|scan|join|provision|announce|mesh|bsgs|code', c, re.I):
        print("   ", c)

# (b) live 193 onboarding state via PC (18.1). UI may be dark now; try both.
from nokia_beacon2 import Beacon2
PASS = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")
print("\n===== (b) 193 live state via PC =====")
hit=False
for host in ["192.168.18.1","192.168.8.193"]:
    try:
        n=Beacon2(host,"admin",PASS)
        if n.login():
            for ep in ["whw_beacon_mode_app_status_web_app.cgi?getWorkMode",
                       "mesh_status_web_app.cgi",
                       "whw_beacon_mode_app_status_web_app.cgi"]:
                try:
                    print("%s -> %s" % (ep, json.dumps(n.get(ep))[:400]))
                except Exception as e:
                    print("%s -> ERR %s" % (ep, str(e)[:60]))
            print("   UI REACHABLE at", host); hit=True; break
    except Exception as e:
        print("   %s unreachable (%s)" % (host, str(e)[:50]))
if not hit:
    print("   193 UI dark on both -> 193 currently not serving mgmt (adopted-like). "
          "The 'announce' will need 193 back in joinable, OR it's already being driven by Beryl.")
print("DONE")


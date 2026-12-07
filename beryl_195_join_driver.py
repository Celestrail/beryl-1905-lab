"""Drive 195's real join remotely (GL-iNet web_whw CGI), then capture Beryl's RX of the genuine PBC.
 [A] grep the saved _195_main*.js bundle for the WPS/mesh/JOIN CGI endpoints + their URL paths
 [B] probe 195's actual CGI base path from Beryl (the bundle names, not /rpc)
 [C] the GL.iNet prelogin/login token flow on 195 (admin/__PSK_CANDIDATE__) to get a session
 [D] read current 195 mesh state + find the exact 'join'/'add-to-mesh'/'onboard-code' trigger
     (set_mesh_info / a WPS-PBC-join / enter-code) - the remote equivalent of 'enter Beryl's code on 195'
 [E] fire the join trigger; tail Beryl gl-mesh + i1905d for the real PBC; verify 195's wpslist/topology flips to joined
"""
import os, sys, json, hashlib, re, time
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [A] 195 bundle: join/mesh/WPS CGI endpoints + URL bases ==")
js = ""
import glob
for f in glob.glob("_195_main*.js"):
    js += open(f, encoding="utf-8", errors="replace").read()
print("bundle bytes: %d" % len(js))
kws = ("join","easymesh","onboard","ap_pin","wps_connect","add_router","mesh_info","prelogin","login","token","api.cgi","web_app","mobileapp","cgi")
for kw in kws:
    for m in list(re.finditer(re.escape(kw), js, re.I))[:3]:
        s=max(0,m.start()-60); e=min(len(js),m.end()+80)
        print("  [%s] ...%s..." % (kw, js[s:e].replace("\n"," ")))
    # URL-ish strings containing the cgi / api base
    for u in set(re.findall(r'["\']([a-zA-Z0-9_/\.\-]+\.cgi)["\']', js)):
        if any(k in u.lower() for k in ("wps","mesh","join","onboard","prelogin","login","api","service","web_app")):
            print("  CGI ->", u)
print("  distinct .cgi names: %s" % sorted(set(re.findall(r'["\']([a-zA-Z0-9_]+\.cgi)["\']', js)))[:30])

print("== [B] 195 CGI base path from Beryl ==")
for base in ("https://192.168.8.195/web_whw/","https://192.168.8.195/"):
    print(" base %s : %s" % (base, bsh("curl -sk -o /dev/null -w '%%{http_code}' %s 2>&1" % base)))

print("== [C] 195 GL.iNet prelogin + login token flow (admin/__PSK_CANDIDATE__) ==")
import urllib.request, ssl
# use python locally to talk to 195 over the ICS bridge? No - PC is NAT-cut. Do it FROM BERYL via curl.
# GL.iNet web_whw: POST https://<ip>/web_whw/api/... ? The bundle 'get_prelogin_info' -> prelogin_status_web_app.cgi
# Classic GL.iNet: POST /rpc (challenge) is SDK3/4; web_whw is the newer 'Nokia' skin but same backend.
# Try the prelogin cgi directly.
P195 = "https://192.168.8.195"
print(" prelogin_status : ", bsh("curl -sk '%s/web_whw/prelogin_status_web_app.cgi' -H 'Content-Type: application/json' 2>&1 | head -c 300" % P195))
print(" login.cgi probe : ", bsh("curl -sk '%s/web_whw/login_web_app.cgi' -X POST -H 'Content-Type: application/json' -d '{\"username\":\"admin\",\"password\":\"__PSK_CANDIDATE__\"}' 2>&1 | head -c 300" % P195))
# The Angular app talks to a specific api base; find it
print(" api base in bundle: ", bsh("grep -aoE '\"[^\"]*api[^\"]*\"' _195_main*.js 2>/dev/null | head" ))  # local
for u in set(re.findall(r'["\'](/[a-zA-Z0-9_/\.\-]*api[a-zA-Z0-9_/\.\-]*)["\']', js)):
    print("   api path:", u)

print("== [D] current 195 mesh/wps state + join trigger candidates ==")
for ep in ("get_mesh_info","get_wps_connect_ap_pin","get_wps_connect_pbc","get_wps_connection_status","get_prelogin_info"):
    print("  %s -> %s" % (ep, bsh("curl -sk '%s/web_whw/%s_web_app.cgi' 2>&1 | head -c 200" % (P195, ep))))
b.close()
print("DONE")


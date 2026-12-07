"""Find 195's real CGI base + auth so I can remotely reboot it (= automated option-1/2 power-cycle).
 [L] local grep of the saved 195 bundle for the HTTP/API base the Angular app calls
 [B] from Beryl: probe candidate CGI bases (root, /, /web_whw/, /api/, /cgi/) for login + reboot,
     and record a log-line baseline for the PBC capture
"""
import os, sys, re, glob, json, hashlib
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

# ---- [L] local bundle grep for the API base ----
js = ""
for f in glob.glob("_195_main*.js*"):
    js += open(f, encoding="utf-8", errors="replace").read()
print("== [L] bundle: URL / API-base hints ==")
pats = {
  "environment/apiUrl/baseUrl": re.findall(r'(apiUrl|baseUrl|API_BASE|API_ENDPOINT|environment\s*[:=])\s*[:=]\s*["\']([^"\']{2,80})["\']', js),
  "explicit http(s) hosts": sorted(set(re.findall(r'["\'](https?://[^"\']{3,60})["\']', js)))[:10],
  "fetch( literal urls": sorted(set(re.findall(r'fetch\(\s*["\']([^"\']{3,60})["\']', js)))[:20],
  "axios/baseUrl create": re.findall(r'create\([^)]*baseURL[^)]*\)', js)[:3],
  "cgi with a prefix": sorted(set(re.findall(r'["\'](/[a-zA-Z0-9_/\.\-]*?)([a-zA-Z0-9_]+_web_app\.cgi)["\']', js)))[:20],
}
for k,v in pats.items():
    print("  %s:" % k, (v if v else "(none)"))
# the endpoint-name -> cgi mapping object: find the surrounding base prefix used in calls
m = re.search(r'\{\s*get_prelogin_info:\s*["\']([a-z_]+\.cgi)["\']', js)
if m: print("  get_prelogin_info maps to:", m.group(1))

# ---- [B] probe 195 CGI bases from Beryl + record baseline ----
b = BerylSSH()
def bsh(cmd, t=40):
    rc, out, err = b.run(cmd, timeout=t)
    return (out or "").strip()

H = "192.168.8.195"
print("\n== [B] 195 CGI base probe (from Beryl) ==")
bases = ["", "/web_whw", "/web_whw/", "/api", "/cgi", "/whw"]
for base in bases:
    for ep in ("login_web_app.cgi","main_web_app.cgi","reboot_web_app.cgi","mesh_status_web_app.cgi"):
        url = "https://%s%s/%s" % (H, base, ep)
        code = bsh("timeout 6 curl -sk -o /dev/null -w '%%{http_code}' '%s' 2>&1" % url.replace("'","'\\''"), t=12)
        c = code.strip().split()[0] if code.strip() else "?"
        if c not in ("404","000",""):
            print("  %s  %-26s -> %s   %s" % (ep, base, c, url))
print("  (only non-404/000 shown above; all-404 means dynamic API needs auth cookies first)")

# login attempt at each reachable base to get a session, then probe reboot
print("\n== [B2] login + reboot-capability probe ==")
def post(url, data):
    d = json.dumps(data).replace("'", "'\\''")
    return bsh("timeout 8 curl -sk -m 7 '%s' -H 'Content-Type: application/json' -d '%s' 2>&1 | head -c 200" % (url.replace("'","'\\''"), d), t=15)
for base in bases:
    for u in (("login_web_app.cgi",{"username":"admin","password":"__PSK_CANDIDATE__"}),
              ("prelogin_status_web_app.cgi",{})):
        url = "https://%s%s/%s" % (H, base, u[0])
        r = post(url, u[1])
        if r and "404 Not Found" not in r and r.strip():
            print("  %s -> %s" % (url, r.strip()[:160]))
            break

# baseline for PBC capture
print("\n== baseline (for the PBC diff) ==")
print("  gl-mesh lines :", bsh("wc -l < /var/log/gl-mesh 2>/dev/null || echo 0"))
print("  i1905d lines  :", bsh("wc -l < /var/log/i1905d.log 2>/dev/null || echo 0"))
print("  i1905d RX e0/ac ever:", bsh("grep -ac 'RX src: e0:1f\\|RX src: ac:8f' /var/log/i1905d.log 2>/dev/null"))
print("  onbd_code now :", bsh("ubus call gl-mesh get_onbd_code 2>/dev/null"))
b.close()
print("DONE")


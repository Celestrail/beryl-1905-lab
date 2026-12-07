"""Map 195's /web_whw/ Angular API from Beryl (curl -sk).
 [1] GET /web_whw/ index -> bundle list
 [2] fetch runtime/main/scripts bundles -> extract API endpoint strings ('/web_whw/api/...', '/api/...', 'auth','login','mesh','join','wps','onboard','easymesh')
 [3] probe likely endpoints: /web_whw/api (auth state), /web_whw/api/login, etc.
"""
import os, sys, re
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return (out or "").strip()

H = "https://192.168.8.195"
print("== [1] /web_whw/ index ==")
idx = bsh("timeout 10 curl -sk %s/web_whw/ 2>/dev/null" % H, t=30)
print(idx[:1200])
bundles = re.findall(r'src="([^"]+\.js)"', idx)
print("bundles:", bundles)

print("== [2] endpoint strings in bundles ==")
found = set()
for bfile in bundles:
    url = "%s/web_whw/%s" % (H, bfile) if not bfile.startswith('/') else "%s%s" % (H, bfile)
    js = bsh("timeout 20 curl -sk '%s' 2>/dev/null" % url.replace("'", "'\\''"), t=40)
    print("-- %s (%d bytes)" % (bfile, len(js)))
    for pat in re.findall(r"'(/?web_whw/api/[^'\"]{0,60})'|\"(/?web_whw/api/[^\"]{0,60})\"|'(/api/[^'\"]{0,50})'\"", js):
        found.update(x for x in pat if x)
    # also bare 'api/' or known keyword URLs
    for m in re.findall(r'["\']([a-z_/]*(?:login|auth|token|mesh|join|onboard|wps|easymesh|pair|api)[a-z_/]{0,40})["\']', js, re.I):
        found.add(m)
    # save for later
    open(os.path.join(os.getcwd(), "_195_%s.js" % bfile.split("/")[-1]), "w").write(js)
print("endpoint candidates (%d):" % len(found))
for x in sorted(found)[:80]:
    print("   ", x)

print("== [3] probe top candidates (unauth, expect 401/403 if API live) ==")
cands = [x for x in sorted(found) if "/" in x][:20]
for c in cands:
    code = bsh("timeout 8 curl -sk -o /dev/null -w '%{http_code}' '%s' ; echo" % (("%s/web_whw/%s" % (H, c) if not c.startswith('/') else "%s%s" % (H, c)).replace("'", "'\\''")), t=15)
    print("   %-40s -> %s" % (c, code.strip() or "?"))
b.close()
print("DONE")

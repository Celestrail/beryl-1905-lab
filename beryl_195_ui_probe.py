"""Identify 195's actual admin stack + API surface (from Beryl, https:443).
 [1] GET / root -> title / framework hints
 [2] probe common API roots: /api /api/ /status /mobileapp /gl /rpc (443)
 [3] any JS bundles -> grep for endpoint names
 [4] check 195 for GL.iNet hints in root page (sdk, gl- prefix assets)
"""
import os, sys
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=40):
    rc, out, err = b.run(cmd, timeout=t)
    return (out or "").strip()

print("== [1] root page ==")
root = bsh("timeout 10 curl -sk https://192.168.8.195/ 2>/dev/null | head -c 3000")
print(root[:2500])
print("...")
print("== [2] API root probes ==")
for p in ("/api","/api/","/status","/mobileapp","/mobileapp/","/gl","/rpc/","/system","/api/system","/login","/user"):
    r = bsh("timeout 8 curl -sk -o /dev/null -w '%{http_code}' https://192.168.8.195" + p + " ; echo", t=15)
    print("  %-14s -> %s" % (p, r))
print("== [3] JS bundle scan ==")
js = bsh("J=$(timeout 10 curl -sk https://192.168.8.195/ 2>/dev/null | grep -oE 'src=[\"'\\x27][^\"'\\x27]*\\.js[^\"'\\x27]*' | head -3 | sed \"s/src=[^\\x27]*\\x27//\" | sed 's/\"//g'); echo bundles: $J; "
         "for f in $J; do timeout 8 curl -sk \"https://192.168.8.195$f\" 2>/dev/null | grep -aoE '(/api/[a-z_/]+|/rpc|/mobileapp[^\"\\x27 ]{0,20}|work_mode|wps|onboard)' | sort -u | head -12; done", t=60)
print(js if js else "(no JS endpoints found)")
print("== [4] GL.iNet hints ==")
print(bsh("timeout 10 curl -sk https://192.168.8.195/ 2>/dev/null | grep -aoiE 'gl-?inet|sdk[0-9.]*|glinet' | sort -u | head"))
b.close()
print("DONE")

"""Download Beacon 2 web bundle and locate the login flow implementation."""
import requests, urllib3, re, sys
urllib3.disable_warnings()

host = "192.168.8.193"
base = "https://%s" % host
s = requests.Session(); s.verify = False

r = s.get(base + "/", timeout=15)
html = r.text
files = re.findall(r'(?:src|href)="([^"]+\.(?:js|css))"', html)
print("assets:", files)

for f in files:
    url = base + f if f.startswith("/") else base + "/web_whw/" + f
    try:
        js = s.get(url, timeout=30).text
    except Exception as e:
        print("fail", f, e); continue
    print("\n##### %s (%d bytes) #####" % (f, len(js)))
    hits = set(re.findall(r"[a-z0-9_\-]*web_app\.cgi[a-zA-Z0-9_\-.?=&]*", js))
    print("cgi endpoints:", sorted(hits)[:60])
    for kw in ["login_web_app", "userName=", "randomKey", "salt", "crypt", "SHA256", "aes", "AES", "encrypted=1", "nohash", "hPassword"]:
        m = [x.start() for x in re.finditer(re.escape(kw), js)]
        if m:
            print("  kw %-16s x%d" % (kw, len(m)))
    # dump windows around login_web_app
    for m in re.finditer("login_web_app", js):
        a = max(0, m.start()-400); b = min(len(js), m.start()+600)
        print("\n--- login context ---\n", js[a:b])
        break

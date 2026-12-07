"""Reach HB710 UI at 192.168.8.142 (Beryl lease). Identify the login flow (vendor UI vs
TP-Link ID) so we don't guess the POST. Read-only: GET the root, capture title + form fields +
any auth endpoint hints. Try both 80 and 443."""
import os, sys, re, json, ssl, urllib.request, urllib.error

HOST = "192.168.8.142"
ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE

def get(url, timeout=10):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        r = urllib.request.urlopen(req, timeout=timeout, context=ctx)
        return r.status, r.read(200000), r.geturl()
    except urllib.error.HTTPError as e:
        return e.code, e.read(200000), url
    except Exception as e:
        return None, str(e).encode()[:300], url

for proto in ["http", "https"]:
    url = "%s://%s/" % (proto, HOST)
    code, body, final = get(url)
    print("==== %s ====" % url)
    print("status:", code, "| final:", final)
    txt = body.decode("utf-8", "replace")
    m = re.search(r"<title[^>]*>(.*?)</title>", txt, re.I | re.S)
    print("title:", m.group(1).strip()[:120] if m else "(none)")
    # vendor fingerprints
    for marker in ["TP-Link", "TPLink", "tplink", "Deco", "Deco,", "Deco]", "EasyMesh",
                   "Huawei", "ASUS", "Netgear", "MiRouter", "login", "username", "password",
                   "userId", "email", "tplogin", "roam", "router"]:
        c = txt.lower().count(marker.lower())
        if c:
            print("  marker %-12s x%d" % (marker, c))
    # form fields
    fields = re.findall(r'<input[^>]+name=["\']([^"\']+)["\'][^>]*>', txt, re.I)
    if fields:
        print("  form fields:", fields[:15])
    # action endpoints / login urls referenced
    acts = sorted(set(re.findall(r'(?:action|href|src|url)\s*[:=]\s*["\']([^"\']*(?:login|auth|token|check|api)[^"\']*)["\']', txt, re.I)))
    if acts:
        print("  login-ish urls:", acts[:12])
    if code in (None, 0, 404, 403) or len(txt) < 50:
        print("  (thin / not the UI)")
    print()

print("DONE")

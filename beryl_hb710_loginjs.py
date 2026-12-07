"""Extract HB710's TP-Link login endpoint + encryption from its JS, then attempt the LOCAL
admin login (password __HB710_UI_PW__) at 192.168.8.142. TP-Link devices POST an obfuscated token;
read lib.js / the inline login handler to get the real URL + method before firing."""
import os, sys, re, ssl, json, urllib.request, urllib.error
HOST = "192.168.8.142"
PW = "__HB710_UI_PW__"
ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
def get(path, timeout=15):
    try:
        req = urllib.request.Request("https://%s%s" % (HOST, path), headers={"User-Agent": "Mozilla/5.0"})
        r = urllib.request.urlopen(req, timeout=timeout, context=ctx)
        return r.status, r.read(600000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read(600000).decode("utf-8", "replace")
    except Exception as e:
        return None, "ERR %s" % str(e)[:200]

# 1) root page inline login logic
c, root = get("/")
# find where login is triggered (the #pc-login-btn handler + ajax call)
print("===== root: login ajax / api strings =====")
for kw in ["ajax", "\$.post", "\$.get", "post(", "login", "api/", "checkcode", "token=", "verify", "getcheckcode", "/stok=", "stok"]:
    hits = [m for m in re.finditer(re.escape(kw), root)][:4]
    for h in hits:
        seg = root[max(0, h.start()-70):h.end()+90].replace("\n", " ")
        if any(t in seg for t in ["post", "get", "api", "url", "stok", "token", "checkcode"]):
            print("  [%s] %s" % (kw, seg[:150]))
# 2) the login JS
for js in ["../js/lib.js", "../js/tpEncrypt.js", "../js/gdprProxy.js"]:
    c2, body2 = get(js)
    if c2 != 200 or "ERR" in body2[:4]:
        print("\n%s -> status %s" % (js, c2)); continue
    print("\n===== %s : login-relevant =====" % js)
    for kw in ["/api/", "login", "post(", "token", "checkcode", "encrypt", "stok", "verify", "getCheckcode", "auth"]:
        for m in list(re.finditer(kw, body2, re.I))[:2]:
            print("   ", body2[max(0, m.start()-45):m.end()+70].replace("\n", " ")[:115])
print("\nDONE-READ")


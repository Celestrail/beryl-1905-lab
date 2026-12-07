"""Deep-read HB710 TP-Link login page at https://192.168.8.142/ to find the exact login flow:
 <form> actions/methods, input fields+names, hidden tokens, inline JS login logic, and API
 endpoint strings (/api/..., checkcode/captcha, token). Then we know which credential to send
 (local admin password __HB710_UI_PW__ vs TPLink cloud email) and how."""
import os, sys, re, ssl, urllib.request, json, urllib.error
HOST = "192.168.8.142"
ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
def get(path, timeout=15):
    try:
        req = urllib.request.Request("https://%s%s" % (HOST, path), headers={"User-Agent": "Mozilla/5.0", "Accept": "*/*"})
        r = urllib.request.urlopen(req, timeout=timeout, context=ctx)
        return r.status, r.read(400000).decode("utf-8", "replace"), r.geturl()
    except urllib.error.HTTPError as e:
        return e.code, e.read(400000).decode("utf-8", "replace"), path
    except Exception as e:
        return None, "ERR %s" % str(e)[:200], path

code, body, final = get("/")
print("status", code, "final", final, "len", len(body))

# forms
print("\n===== <form> tags =====")
for m in re.finditer(r'<form[^>]*>', body, re.I):
    print("  ", m.group(0)[:200])
# input fields (name+type+id)
print("\n===== input fields =====")
for m in re.finditer(r'<input[^>]*>', body, re.I):
    tag = m.group(0)
    name = re.search(r'name=["\']([^"\']+)["\']', tag)
    typ = re.search(r'type=["\']([^"\']+)["\']', tag)
    hid = re.search(r'id=["\']([^"\']+)["\']', tag)
    if name or typ:
        print("  type=%s name=%s id=%s" % (typ.group(1) if typ else "?", name.group(1) if name else "?", hid.group(1) if hid else ""))
# select / button
print("\n===== selects / submit buttons =====")
for m in re.finditer(r'<(select|button)[^>]*>.*?</\\1>|<(select|button)[^>]+/?>', body, re.I):
    print("  ", m.group(0)[:160])
# hidden tokens
print("\n===== hidden inputs =====")
for m in re.finditer(r'<input[^>]*type=["\']?hidden[^>]*>', body, re.I):
    print("  ", m.group(0)[:160])

# JS files
print("\n===== script srcs =====")
for m in re.finditer(r'<script[^>]+src=["\']([^"\']+)["\']', body, re.I):
    print("  ", m.group(1))
# endpoint / api / captcha strings in page + inline JS
print("\n===== endpoint/api/captcha/login strings =====")
seen = set()
for pat in [r'["\']([^"\']*(?:/api/[^"\']*)["\'])', r'checkcode', r'captcha', r'/login[^"\']*$',
            r'token', r'["\']\.(?:login|check|user|auth)[^"\']*["\']']:
    for m in re.finditer(pat, body, re.I):
        s = m.group(0)
        if s not in seen and len(s) < 80:
            seen.add(s); print("  ", s)

# fetch the primary JS (login logic) if present
srcs = re.findall(r'<script[^>]+src=["\']([^"\']+)["\']', body, re.I)
for s in srcs[:4]:
    p = s if s.startswith("/") else "/" + s
    c2, js, _ = get(p)
    if c2 == 200 and len(js) > 200:
        print("\n===== JS %s (login-relevant excerpts) =====" % p)
        for kw in ["login", "checkcode", "captcha", "token", "userId", "email", "password", "api/", "fetch(", "XMLHttp"]:
            for m in list(re.finditer(kw, js, re.I))[:2]:
                print("   ", js[max(0, m.start()-40):m.end()+60].replace("\n", " ")[:110])
print("DONE")


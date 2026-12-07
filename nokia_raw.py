"""Inspect raw login challenge response from Beacon 2."""
import requests, urllib3, sys
urllib3.disable_warnings()

host = sys.argv[1] if len(sys.argv) > 1 else "192.168.8.193"
base = "https://%s" % host

s = requests.Session()
s.verify = False

print("### POST /login_web_app.cgi?nonce  (userName=admin) ###")
r = s.post(base + "/login_web_app.cgi?nonce", data="userName=admin", timeout=15)
print("status:", r.status_code, "ct:", r.headers.get("Content-Type"))
print(repr(r.text[:2000]))

print("\n### GET /login_web_app.cgi?nonce ###")
r = s.get(base + "/login_web_app.cgi?nonce", timeout=15)
print("status:", r.status_code)
print(repr(r.text[:800]))

print("\n### POST /login_web_app.cgi (plain creds) ###")
r = s.post(base + "/login_web_app.cgi", data="userName=admin&password=admin", timeout=15)
print("status:", r.status_code)
print(repr(r.text[:800]))

print("\n### /web/ page head ###")
r = s.get(base + "/", timeout=15)
print("status:", r.status_code, "len:", len(r.text))
print(r.text[:3000])

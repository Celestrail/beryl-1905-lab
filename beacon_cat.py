"""Beacon 2 - probe the authorized command_web_app.cgi?cat / ?pexist surface.

These two endpoints ARE in the admin authorizedcgi list:
  command_web_app.cgi?cat
  command_web_app.cgi?pexist

Goal (read-only): determine whether the beacon's userspace already contains the
parts an EasyMesh agent needs - hostapd / wpa_supplicant / 1905.1 daemon / UCI -
which decides how much work the serial route implies.
"""
import json
import os
import sys
import time
import urllib.parse

sys.path.insert(0, ".")
from nokia_beacon2 import Beacon2

b = Beacon2("192.168.8.193", "admin", os.environ.get("NOKIA_PASS", ""))
if not b.login().get("sid"):
    print("login failed"); sys.exit(1)
print("logged in.\n")


def post(endpoint, params):
    body = "csrf_token=%s" % b.token
    for k, v in params.items():
        body += "&%s=%s" % (k, urllib.parse.quote(str(v), safe=""))
    r = b.s.post(b.base + "/" + endpoint, data=body, timeout=25)
    txt = r.text
    if "\r\n\r\n" in txt:
        txt = txt.split("\r\n\r\n", 1)[1]
    return r.status_code, txt


print("=== 1. cat with no args (learn the parameter name) ===")
for probe in [{}, {"filename": "/etc/passwd"}, {"file": "/etc/passwd"},
              {"path": "/etc/passwd"}, {"cat_file": "/etc/passwd"},
              {"command": "cat /etc/passwd"}, {"cmd": "cat /etc/passwd"},
              {"param": "/etc/passwd"}]:
    try:
        st, tx = post("command_web_app.cgi?cat", probe)
        print(f"  {probe} -> {st} :: {tx[:200]}")
    except Exception as e:
        print(f"  {probe} -> EXC {str(e)[:80]}")
    time.sleep(0.3)

print("\n=== 2. pexist with no args ===")
for probe in [{}, {"filename": "/etc/passwd"}, {"file": "/etc/passwd"},
              {"path": "/etc/passwd"}]:
    try:
        st, tx = post("command_web_app.cgi?pexist", probe)
        print(f"  {probe} -> {st} :: {tx[:200]}")
    except Exception as e:
        print(f"  {probe} -> EXC {str(e)[:80]}")
    time.sleep(0.3)

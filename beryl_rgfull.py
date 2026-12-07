"""Exhaustive: every rgw/serial/bsgs context in the full bundle + all act= values of the
whw_beacon_mode setter. Determines if is_rgwSerialNo is writable from the UI at all."""
import os, re

base = os.getcwd()
src = open(os.path.join(base, "beacon2_main.js"), encoding="utf-8", errors="replace").read()
print("bundle size:", len(src))

# 1) every 'rgw' occurrence with context
for m in re.finditer(r"rgw", src, re.I):
    seg = src[max(0, m.start()-150):m.end()+200].replace("\n", " ")
    print("\n== rgw @%d ==" % m.start())
    print("  ", seg[:330])

# 2) all act= values anywhere in the bundle
acts = set(re.findall(r"act=([A-Za-z_]+)", src))
print("\n=== all act= values ===")
print(sorted(acts))

# 3) all payload keys POSTed to whw_beacon_mode_app_web_app.cgi (the setter)
for m in re.finditer(r"whw_beacon_mode_app_web_app\.cgi.{0,400}", src):
    seg = m.group(0).replace("\n", " ")
    keys = re.findall(r"[&=]([a-zA-Z_]{2,30})=", seg)
    if keys:
        print("\nsetter payload keys:", keys, "| ctx:", seg[:300])

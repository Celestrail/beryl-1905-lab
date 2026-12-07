"""Trace the DEEP_FACTORY_RESET UI component to find the payload P sent with doDeepFactoryReset."""
import os, re
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "beacon2_main.js"),
          encoding="utf-8", errors="replace").read()

# i18n usages of the deep factory strings
for m in re.finditer(r"DEEP_FACTORY_RESET", src):
    ctx = src[max(0, m.start()-500):m.end()+500].replace("\n", " ")
    print("---- DEEP_FACTORY_RESET ctx ----")
    print(ctx[:1000])
    print()

# any restore_web_app cgi variants
seen = set()
for m in re.finditer(r"restore_web_app\.cgi\??[^\"',\s]*", src):
    t = m.group(0)
    if t not in seen:
        seen.add(t)
        print("restore cgi:", t)

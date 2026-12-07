"""Find the payload shape of setBridgemodeinfo (whw_beacon_mode_app_web_app.cgi) in the UI bundle."""
import os, re

path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "beacon2_main.js")
src = open(path, encoding="utf-8", errors="replace").read()

# 1) call sites of setBridgemodeinfo
for m in re.finditer(r"setBridgemodeinfo", src):
    ctx = src[max(0, m.start()-400):m.end()+500].replace("\n", " ")
    print("---- setBridgemodeinfo ctx ----")
    print(ctx[:800])
    print()

# 2) any object literal keys near 'Bridgemode' / 'bridgeMode'
for m in re.finditer(r"[{][^{}]*[Bb]ridge[^{}]*[}]", src):
    s = m.group(0)
    if len(s) < 400:
        print("---- literal ----")
        print(s)
        if m.start() > 2000000:
            break

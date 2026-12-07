"""Find the POST payload key for setBridgemodeinfo + any OnboardStatus/ROOT flip control."""
import os, re
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "beacon2_main.js"), encoding="utf-8", errors="replace").read()

# where the UI actually calls the setter and what object it passes
for m in re.finditer(r"\.setBridgemodeinfo\(", src):
    print("---- call site ----")
    print(src[max(0, m.start()-300):m.end()+400].replace("\n", " ")[:650])
    print()

# field names that would be the POST body
for key in ["bridgeMode", "bridge_mode", "is_Bridge_mode", "setBridge", "bridgeSSID", "bridge_ssid", "workMode", "setWorkMode", "onboardStatus", "OnboardStatus", "setRoot", "rootMode"]:
    ms = [x.start() for x in re.finditer(re.escape(key), src)]
    if ms:
        s = ms[0]
        print("%s (%d): %s" % (key, len(ms), src[max(0,s-100):s+180].replace("\n", " ")[:260]))
        print()

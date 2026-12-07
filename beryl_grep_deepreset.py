"""Find how the UI triggers do_deep_factory_reset (URL, method, payload)."""
import os, re
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "beacon2_main.js"),
          encoding="utf-8", errors="replace").read()

for m in re.finditer(r"do_deep_factory_reset", src):
    print("---- ctx ----")
    print(src[max(0, m.start()-350):m.end()+450].replace("\n", " ")[:800])
    print()

# also the reboot CGI if present
for name in ["reboot", "device_reboot", "rebootRouter", "sysreboot"]:
    ms = [x.start() for x in re.finditer(r'"%s"' % name, src)]
    if ms:
        s = ms[0]
        print("%s -> %s" % (name, src[max(0,s-200):s+200].replace("\n"," ")[:350]))
        print()

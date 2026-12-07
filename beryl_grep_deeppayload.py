"""Find the call-site payload of doDeepFactoryReset / doFactoryDefault in the UI bundle."""
import os, re
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "beacon2_main.js"),
          encoding="utf-8", errors="replace").read()

for name in ["doDeepFactoryReset", "doFactoryDefault", "startDeepFactory", "deep_factory"]:
    for m in re.finditer(re.escape(name), src):
        ctx = src[max(0, m.start()-400):m.end()+400].replace("\n", " ")
        # only show call sites (not the defs already seen)
        if "getRequestModel" not in ctx[m.start()-400:m.end()][-450:]:
            print("==== %s ====" % name)
            print(ctx[:800])
            print()

# common factory-reset POST body keys
for key in ["deepFactory", "deep_factory", "resetType", "factoryType", "csp", "CSP", "deleteCsp", "wipeCsp"]:
    ms = [x.start() for x in re.finditer(re.escape(key), src)]
    if ms:
        s = ms[0]
        print("%s (%d hits): %s" % (key, len(ms), src[max(0,s-150):s+200].replace("\n"," ")[:300]))

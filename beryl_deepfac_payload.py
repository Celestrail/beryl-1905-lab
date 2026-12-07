"""Offline, bounded: does the bundle ever WRITE is_rgwSerialNo, and what exact payload does the
deep-factory button post? This decides whether 'repoint off itself' is a config write (unlikely)
or only reachable by a BSGS CSP wipe."""
import os, re, glob

base = os.getcwd()
files = [os.path.join(base, "beacon2_main.js")] + glob.glob(os.path.join(base, "out", "chunks", "*.js"))
allsrc = []
for f in files:
    allsrc.append((os.path.basename(f), open(f, encoding="utf-8", errors="replace").read()))

print("===== is_rgwSerialNo: any WRITE (assignment to a value, not just [] default) =====")
for nm, src in allsrc:
    for m in re.finditer(r"is_rgwSerialNo", src):
        ctx = src[max(0, m.start()-120):m.end()+120].replace("\n", " ")
        # a write would assign a serial / serial array; defaults are []
        if re.search(r"is_rgwSerialNo\s*=\s*(?!\[\s*\])", ctx):
            print("  WRITE [%s]: %s" % (nm, ctx[:240]))
print("  (if nothing above, is_rgwSerialNo is read-only - it only comes from GET_MESH_INFO)")

print("\n===== deep_factory / factory_default / reboot payload construction =====")
for nm, src in allsrc:
    for kw in ["deep_factory", "deepFactory", "do_deep_factory", "factory_default", "doFactoryDefault"]:
        for m in re.finditer(kw, src):
            ctx = src[max(0, m.start()-80):m.end()+200].replace("\n", " ")
            if any(t in ctx for t in ["data=", "act=", "SerialNumber", "csrf", "requestModel", "POST"]):
                print("  [%s] %s -> %s" % (nm, kw, ctx[:280]))

print("\n===== all 'restore' cgi endpoints =====")
seen = set()
for nm, src in allsrc:
    for m in re.finditer(r"([a-z_]*restore[a-z_]*\.cgi\??[a-z0-9_=&-]*)", src, re.I):
        s = m.group(1)
        if s not in seen:
            seen.add(s); print("  ", s)
print("DONE")

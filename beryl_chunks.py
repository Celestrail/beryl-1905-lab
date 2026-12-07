"""Fetch runtime.js from 193, extract the lazy-chunk name map, download every chunk,
then grep for doDeepFactoryReset / doFactoryDefault call sites with their payloads."""
import os, re, ssl, urllib.request, json

BASE = "https://192.168.18.1/web_whw/"
ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
os.makedirs(os.path.join(OUT, "chunks"), exist_ok=True)

def fetch(name):
    p = os.path.join(OUT, "chunks", name)
    if os.path.exists(p) and os.path.getsize(p) > 100:
        return open(p, encoding="utf-8", errors="replace").read()
    r = urllib.request.urlopen(BASE + name, context=ctx, timeout=30)
    data = r.read().decode("utf-8", "replace")
    open(p, "wb").write(data.encode("utf-8"))
    print("fetched", name, len(data))
    return data

rt = fetch("runtime.3a6d1acc317438f9.js")
print("runtime:", len(rt))

# Angular/webpack chunk name patterns
names = set(re.findall(r'[\'"](chunk-[\w.]+\.js)[\'"]', rt))
names |= set(re.findall(r'[\'"](chunk-\d+\.js)[\'"]', rt))
# webpack 5 also maps numeric ids -> "chunk-" + id + ".js"
nums = set(re.findall(r'\bid:(\d{1,6})\}', rt))
names |= set("chunk-%s.js" % n for n in nums)
print("chunk names found:", len(names))
print(sorted(names)[:30])

found = []
for i, nm in enumerate(sorted(names)):
    try:
        src = fetch(nm)
    except Exception as ex:
        print("chunk", nm, "fetch failed:", str(ex)[:60]); continue
    for m in re.finditer(r"doDeepFactoryReset\(|doFactoryDefault\(|deep_factory|factory_default|START_DEEP", src):
        ctxs = src[max(0, m.start()-350):m.end()+450].replace("\n", " ")
        print("\n==== %s @%d ====" % (nm, m.start()))
        print(ctxs[:780])
        found.append(nm)

print("\nchunks with hits:", found)

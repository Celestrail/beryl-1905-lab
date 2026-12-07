"""Fetch live 193 main.js; find the chunk containing the reset UI + doDeepFactoryReset call site."""
import os, re, urllib.request

BASE = "https://192.168.18.1/web_whw/"
import ssl
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

def fetch(name):
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", name)
    r = urllib.request.urlopen(BASE + name, context=ctx, timeout=30)
    data = r.read()
    open(p, "wb").write(data)
    print(name, len(data), "bytes ->", p)
    return data.decode("utf-8", "replace")

main = fetch("main.d55f48477b4a6570.js")

# 1) chunk name map: Angular lazy chunks are referenced as "chunk-XXXX.js"
chunks = sorted(set(re.findall(r'chunk-[0-9a-f]{8,10}\.js', main)))
print("chunk refs in main:", len(chunks), chunks[:40])

# 2) does main itself hold the call site with a payload object?
for m in re.finditer(r"doDeepFactoryReset", main):
    print("\n---- main doDeepFactoryReset ctx ----")
    print(main[max(0, m.start()-400):m.end()+500].replace("\n", " ")[:900])

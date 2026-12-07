"""Find hashFlag, getNonce request shape, R() crypt, encrypt_post_data."""
import re
js = open("beacon2_main.js", encoding="utf-8").read()

def show(kw, before=350, after=700, maxn=6):
    idxs = [m.start() for m in re.finditer(re.escape(kw), js)]
    print("\n######## %s : x%d  %s ########" % (kw, len(idxs), idxs[:10]))
    for i, ix in enumerate(idxs[:maxn]):
        a = max(0, ix - before); b = min(len(js), ix + after)
        print("\n--- %s[%d] @%d ---" % (kw, i, ix))
        print(js[a:b])

show("hashFlag", 300, 500, 8)
show("getNonce", 200, 400, 4)

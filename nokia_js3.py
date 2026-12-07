"""Find the getNonce handler + crypto in the Beacon 2 bundle."""
import requests, urllib3, re
urllib3.disable_warnings()

base = "https://192.168.8.193"
s = requests.Session(); s.verify = False
js = s.get(base + "/web_whw/main.d55f48477b4a6570.js", timeout=60).text
open("beacon2_main.js", "w", encoding="utf-8").write(js)
print("saved beacon2_main.js len:", len(js))

for kw in ["getNonce", "RandomKeyhash", "encrypted=1", "nohash", "hPassword", "enckey", "enciv", "userhash", "sha256_crypt", "crypt(", "pubkey", "sid", "csrf"]:
    idxs = [m.start() for m in re.finditer(re.escape(kw), js)]
    print("%-16s x%-4d %s" % (kw, len(idxs), idxs[:12]))

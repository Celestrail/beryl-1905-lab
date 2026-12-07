"""Extract the Beacon 2 login routine from main bundle."""
import requests, urllib3, re
urllib3.disable_warnings()

base = "https://192.168.8.193"
s = requests.Session(); s.verify = False
js = s.get(base + "/web_whw/main.d55f48477b4a6570.js", timeout=60).text
print("len:", len(js))

def window(around, before=600, after=1400):
    a = max(0, around - before); b = min(len(js), around + after)
    return js[a:b]

# find each occurrence of 'userName='
idxs = [m.start() for m in re.finditer("userName=", js)]
print("\nuserName= occurrences:", len(idxs))
for i, ix in enumerate(idxs):
    print("\n===== context %d @%d =====" % (i, ix))
    print(window(ix, 500, 900))

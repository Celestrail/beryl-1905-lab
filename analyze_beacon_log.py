import re, collections, time

log = open("pc_l1_beacon.log", encoding="utf-8", errors="replace").read().splitlines()
# only lines mentioning S9 137.138
s9 = [l for l in log if "137.138" in l]
# request lines: "HH:MM:SS GET /path" or "HH:MM:SS POST /path"
pat = re.compile(r"^(\d\d:\d\d:\d\d)\s+(GET|POST)\s+(\S+)\s+192\.168\.137\.138")
c = collections.Counter()
order = []
first_ts = {}
for l in s9:
    m = pat.match(l)
    if m:
        ts, meth, path = m.groups()
        key = meth + " " + path
        c[key] += 1
        if key not in first_ts:
            first_ts[key] = ts
# print sorted by count
for k, v in c.most_common(40):
    print("%4d x  first=%s  %s" % (v, first_ts[k], k))

print()
# last 25 request lines raw (with timestamps)
print("=== last 25 S9 request lines ===")
reqs = [l for l in s9 if re.match(r"^\d\d:\d\d:\d\d\s+(GET|POST) /", l)]
for l in reqs[-25:]:
    print(l[:130])

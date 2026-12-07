"""Fetch all 14 live chunks from 193, grep for reset/mode call sites + payloads."""
import os, re, ssl, urllib.request

BASE = "https://192.168.18.1/web_whw/"
ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "chunks")
os.makedirs(OUT, exist_ok=True)

CHUNKS = {32: "8dae6a257751c8b8", 119: "72cef3b6a55d6db3", 152: "55a79504c4f35ab2",
          255: "a5825ef2dcd5a0fd", 294: "8383ef2d5890924b", 390: "fa1519dd52f8a890",
          412: "9706d586a2c17e32", 427: "3ab5fc7008a2092c", 592: "e8052c467830413c",
          632: "c6c103ab0ef19a88", 634: "12407d9d2d198085", 660: "572905d636903b04",
        685: "ea6c4320bfc78752", 733: "7bea0b77deb52a2d", 848: "4dc0f317cac5bb22", 973: "8a954ab24170910a"}

srcs = {}
for cid, h in CHUNKS.items():
    name = ("common" if cid == 592 else str(cid)) + "." + h + ".js"
    try:
        r = urllib.request.urlopen(BASE + name, context=ctx, timeout=30)
        data = r.read().decode("utf-8", "replace")
        open(os.path.join(OUT, name), "w", encoding="utf-8").write(data)
        srcs[cid] = data
        print("fetched", name, len(data))
    except Exception as ex:
        print("FAIL", name, str(ex)[:80])

pat = re.compile(r"doDeepFactoryReset\s*\(|doFactoryDefault\s*\(|setBridgemodeinfo\s*\(|deep_factory|DEEP_FACTORY", )
for cid, src in srcs.items():
    for m in pat.finditer(src):
        print("\n==== chunk %d @%d ====" % (cid, m.start()))
        print(src[max(0, m.start()-400):m.end()+500].replace("\n", " ")[:880])

"""[1] exact gl-mesh uci file (250B - full gate config); [2] preconfig require real error (debug.message);
 [3] images.json structure -> MT3000 image URL; [4] gl-inet/glinet ipk tree search for gl-sdk5-mesh."""
import os, sys, json, re, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def bsh(cmd, t=50):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] /etc/config/gl-mesh raw (the 250B gate config) ==")
print(bsh("cat /etc/config/gl-mesh; echo '--- backup variants diff ---'; "
          "for f in /etc/config/gl-mesh.bak*; do echo \"[$f]\"; cat \"$f\" 2>/dev/null | head -20; done | head -50", t=30))

print("== [2] preconfig require real error + features.lua (tiny, has ONBOARDING_POLICY flag) ==")
print(bsh("cat > /tmp/_pc3.lua <<'LPEND'\n"
          "local ok, res = pcall(require, 'gl.mesh.preconfig')\n"
          "io.write('ok='..tostring(ok))\n"
          "if not ok then io.write(' dbgmsg='..tostring(debug.getmetatable and 'na')..'\n') end\n"
          "io.write(' err-type='..type(res)..'\n')\n"
          "io.write(' err='..tostring(res)..'\n')\n"
          "-- features.lua is small: cat it (readable? check magic)\n"
          "local fh = io.open('/usr/local/lib/lua/5.4/gl/mesh/features.lua')\n"
          "if fh then local d = fh:read(64); io.write('features.lua head: ')\n"
          "  io.write((d:match('^\\89\\50\\75\\4') and 'BYTECODE' or 'SOURCE')..'\n')\n"
          "  if not d:match('^\\89\\50\\75\\4') then io.write(d..'\n') end fh:close() end\n"
          "-- check onbd_controller.lua magic\n"
          "local fh2 = io.open('/usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua')\n"
          "if fh2 then local d2 = fh2:read(4); io.write('onbd_controller.lua: ')\n"
          "  io.write((d2:match('^\\89\\50\\75\\4') and 'COMPILED-BYTECODE' or 'PLAIN')..'\n') fh2:close() end\n"
          "io.write('PC3_DONE\\n')\nLPEND\n"
          "/usr/bin/eco /tmp/_pc3.lua 2>&1 | head -20; rm -f /tmp/_pc3.lua", t=45))

print("== [3] images.json -> MT3000 firmware ==")
s = json.load(open("glinet_images.json", encoding="utf-8"))
profs = s.get("profiles", {})
print("profile keys:", list(profs.keys())[:40])
mt = [k for k in profs if re.search(r"mt3000|falcon", k, re.I)]
print("MT3000/falcon profiles:", mt)
for k in mt:
    v = json.dumps(profs[k])
    print("PROF", k, ":", v[:600])
# also search raw text
raw = json.dumps(s)
for m in re.finditer(r'[Mm][Tt]3000|[Ff]alcon', raw):
    print("RAW:", raw[max(0,m.start()-150):m.start()+250].replace("\\n"," ")[:400]); break
if not mt and not re.search(r'[Mm][Tt]3000|[Ff]alcon', raw):
    print("no MT3000 in profiles; all profile keys:", json.dumps(list(profs.keys()))[:800])

b.close()

# [4] gl-inet/glinet repo tree (1.7GB - use API trees with sparse)
print("== [4] gl-inet/glinet repo: find gl-sdk5-mesh ipk + firmware images ==")
import urllib.request
def gh_api(url):
    req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0","Accept":"application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())
try:
    # default branch
    br = gh_api("https://api.github.com/repos/gl-inet/glinet").get("default_branch","master")
    print("default branch:", br)
    # top-level tree
    tree = gh_api("https://api.github.com/repos/gl-inet/glinet/git/trees/%s" % br)
    top = [i["path"] for i in tree["tree"]]
    print("top-level:", top[:30])
    # look for mt7981/falcon-ish dirs
    for d in top:
        if re.search(r"mt798|falcon|mt3000|a53|arm64|image", d, re.I):
            print("cand dir:", d)
            t2 = gh_api("https://api.github.com/repos/gl-inet/glinet/git/trees/%s" % tree["tree"][[i["path"] for i in tree["tree"]].index(d)]["sha"])
            for i in t2["tree"][:40]:
                print("   ", i.get("type"), i.get("path"))
except Exception as e:
    print("api err:", str(e)[:200])
print("DONE")

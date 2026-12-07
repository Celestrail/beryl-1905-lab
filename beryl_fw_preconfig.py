"""[1] pin Beryl GL fw version + ipk owner of /usr/sbin/i1905d; [2] fetch gl-inet/glinet images.json
    -> official MT3000 firmware URL; [3] probe gl.mesh.preconfig API (the vendor's allow-join store)."""
import os, sys, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

# ---- beryl side ----
b = BerylSSH()
def bsh(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] Beryl exact GL fw version ==")
G.login("root", os.environ.get("GLPW","__GLPW__"))
ch = G.rpc("challenge", {"username":"root"})["result"]
cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
    ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
def call(mod,meth,p=None,timeout=None):
    r = G.rpc("call",[sid,mod,meth]+([p] if p is not None else []))
    return r.get("result", r.get("error"))
for meth in ("get_firmware_version","get_version","query_firmware_version","get_software_version"):
    try:
        r = G.rpc("call",[sid,"system",meth])
        res = r.get("result")
        if res and not (isinstance(res,dict) and res.get("message")):
            print("system.%s -> %s" % (meth, json.dumps(res)[:300])); break
        else:
            print("system.%s -> miss" % meth)
    except Exception as e:
        print("system.%s err %s" % (meth, str(e)[:60]))
print("amx device-info:", bsh("cat /etc/amx/device-info/device-info.odl 2>/dev/null | head -40", t=20))
print("fw version proc:", bsh("ls /proc/gl-hw-info/ 2>/dev/null; cat /proc/gl-hw-info/* 2>/dev/null | head -10", t=20))

print("== [1b] which ipk owns /usr/sbin/i1905d + gl-mesh lua ==")
print(bsh("for f in /usr/lib/opkg/info/*.list; do grep -lE 'usr/sbin/i1905d|gl/mesh/onbd_controller' \"$f\" 2>/dev/null; done; "
          "echo '---'; opkg list-installed 2>/dev/null | grep -aiE 'i1905|gl-mesh|mesh' ; "
          "echo '--- /usr/sbin/gl-mesh head ---'; head -c 60 /usr/sbin/gl-mesh | od -An -c | head -3", t=40))

print("== [3] gl.mesh.preconfig module API (vendor allow-join store) ==")
LUA = r"""
local ok, pre = pcall(require, "gl.mesh.preconfig")
io.write("preconfig ok="..tostring(ok).."\n")
if ok then
  local ks = {}
  for k,_ in pairs(pre) do ks[#ks+1]=k end
  table.sort(ks)
  io.write("keys: "..table.concat(ks, " | ").."\n")
  for k,v in pairs(pre) do
    io.write(string.format("  %s = %s\n", k, type(v)))
    if type(v) == "function" then
      local ups = {}
      local i = 1
      while true do
        local n, vv = debug.getupvalue(v, i)
        if not n then break end
        ups[#ups+1] = n..":"..type(vv)
        i = i + 1
        if i > 12 then break end
      end
      io.write("    upvalues: "..table.concat(ups, ", ").."\n")
    end
  end
end
-- also try calling the getters
local ok2, r = pcall(function() return pre and pre.get and pre.get() end)
if ok2 then io.write("pre.get -> "..tostring(json and json.encode(r) or tostring(r)).."\n") end
local ok3, r3 = pcall(function() return pre and pre.list and pre.list() end)
if ok3 then io.write("pre.list -> "..tostring(r3).."\n") end
local ok4, r4 = pcall(function() return pre and pre.add and pre.add("MAC_17") end)
if ok4 then io.write("pre.add probe (dry) -> "..tostring(r4).."\n") end
io.write("PRECONFIG_DONE\n")
"""
print(bsh("cat > /tmp/_pre.lua <<'AGNEOF'\n%s\nAGNEOF\n/usr/bin/eco /tmp/_pre.lua 2>&1 | head -60; rm -f /tmp/_pre.lua" % LUA, t=60))
b.close()

# ---- PC side: official firmware index ----
print("== [2] official MT3000 firmware (gl-inet/glinet images.json) ==")
import urllib.request
def gh(url):
    req = urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0", "Accept":"application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()
try:
    blob = json.loads(gh("https://api.github.com/repos/gl-inet/glinet/contents/images.json"))
    raw = json.loads(gh("https://api.github.com/repos/gl-inet/glinet/git/blobs/" + blob["sha"]))
    data = raw.get("content","")
    import base64
    txt = base64.b64decode(data).decode(errors="replace") if raw.get("encoding")=="base64" else data
    open("glinet_images.json","w",encoding="utf-8").write(txt)
    print("images.json saved (%d bytes)" % len(txt))
    s = json.loads(txt)
    def walk(o, path=""):
        if isinstance(o, dict):
            for k,v in o.items(): walk(v, path+"/"+str(k))
        elif isinstance(o, list):
            for i,v in enumerate(o[:200]): walk(v, path+"/%d"%i)
        else:
            if isinstance(o,str) and ("MT3000" in o or "MT3000" in str(o).upper()):
                print("HIT:", path, "=", str(o)[:200])
    walk(s)
except Exception as e:
    print("images.json err:", str(e)[:200])
print("DONE")



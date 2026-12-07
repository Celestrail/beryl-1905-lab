"""Locate the pre-admission whitelist (gl.mesh.preconfig) + why the 21:44 trigger scanned nothing.
 [A] find the preconfig module file + its storage (file/uci/tmp) + live state via eco + RPC get_info
 [B] did the restarted i1905d/gl-mesh re-subscribe (client subscribe lines since 21:44)?
 [C] re-trigger with frames while tailing the FULL gl-mesh log (catch the real reject reason)"""
import os, sys, json, hashlib, time, threading, re
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def bsh(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [A1] find preconfig files anywhere ==")
print(bsh("find /rom /usr /etc /tmp /overlay -iname '*preconfig*' 2>/dev/null | head -20; "
          "echo '--- gl-mesh maps ---'; pm=$(pgrep -f 'eco /usr/sbin/gl-mesh' | head -1); echo pid=$pm; "
          "ls -l /proc/$pm/map_files 2>/dev/null | grep -aiE 'preconfig|mesh' | head -8", t=90))

print("== [A2] eco: resolve gl.mesh.preconfig + dump its API/state ==")
ECHO = r"""
local ok, mod, err = pcall(require, 'gl.mesh.preconfig')
print('require ok=' .. tostring(ok) .. ' err=' .. tostring(err))
if ok and type(mod) == 'table' then
  local ks = {}
  for k, v in pairs(mod) do ks[#ks+1] = k .. '(' .. type(v) .. ')' end
  print('API: ' .. table.concat(ks, ' '))
  for _, name in ipairs({'get','list','nodes','state','allowed_factory_macs','add','set','load'}) do
    if mod[name] then
      local okv, r = pcall(mod[name])
      print(name .. ' -> ' .. tostring(r))
    end
  end
end
print('--- searchers for gl.mesh.preconfig ---')
local found = false
for _, f in ipairs(package.searchers or package.loaders or {}) do
  local p, msg = f('gl.mesh.preconfig')
  if p then print('FOUND: ' .. tostring(p)); found = true break end
end
if not found then print('no searcher resolved gl.mesh.preconfig') end
print('package.path: ' .. (package.path or '(nil)'))
print('--- gl.mesh_preconfig (underscore form) ---')
local ok2, m2, e2 = pcall(require, 'gl.mesh_preconfig')
print('require ok=' .. tostring(ok2) .. ' err=' .. tostring(e2))
if ok2 then
  local r = m2.get_factory_macs()
  local n = 0
  for _ in ipairs(r.macs or {}) do n = n + 1 end
  print('factory_macs count=' .. n)
end
"""
print(bsh("cat > /tmp/_pc.lua <<'PEOF'\n%s\nPEOF\n/usr/bin/eco /tmp/_pc.lua 2>&1 | head -30; rm -f /tmp/_pc.lua" % ECHO, t=40))

def rpc_call(m, p=None):
    G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
        ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))

print("== [A3] RPC get_info / preconfig-ish ==")
for meth, p in (("get_info", None), ("get_status", {})):
    r = rpc_call(meth, p)
    s = json.dumps(r) if r is not None else "None"
    print("%s ->" % meth, s[:400])

print("== [B] i1905d re-subscribe + gl-mesh i1905 init since 21:44 ==")
print(bsh("echo '--- i1905d client subscribe (recent) ---'; "
          "awk '$0 ~ /2026\/12\/05 21:4/' /var/log/i1905d.log 2>/dev/null | grep -a 'subscribe' | tail -5; "
          "echo '--- gl-mesh log since 21:44 (i1905/onbd lines) ---'; "
          "grep -a '2026/12/05 21:4' /var/log/gl-mesh 2>/dev/null | grep -aiE 'i1905|onbd|subscrib|init' | tail -12; "
          "echo '--- procs ---'; ps -w | grep -aE '[i]1905d|[g]l-mesh' | head -4", t=40))

print("== [C] fire frames + trigger + FULL gl-mesh tail for 50s ==")
f193 = bsh("cat /tmp/_fz_193_se.hex 2>/dev/null").strip()
f195 = bsh("cat /tmp/_fz_195_se.hex 2>/dev/null").strip()
before = int(bsh("wc -l < /var/log/gl-mesh").strip() or 0)
if f193 and f195:
    from scapy.all import conf, Ether, Raw, sendp
    IF = next((k for k in conf.ifaces if "3B1A51C4" in k.upper()), None)
    F193 = Ether(dst="MAC_03", src="MAC_17", type=0x893a) / Raw(load=bytes.fromhex(f193))
    F195 = Ether(dst="MAC_03", src="MAC_24", type=0x893a) / Raw(load=bytes.fromhex(f195))
    stop = {"run": True}
    def pump():
        end = time.time() + 45
        while stop["run"] and time.time() < end:
            sendp(F193, iface=IF, loop=0, verbose=False)
            sendp(F195, iface=IF, loop=0, verbose=False)
            time.sleep(2.5)
    p = threading.Thread(target=pump, daemon=True); p.start()
    time.sleep(5)
    print("trigger ->", json.dumps(rpc_call("trigger_onbd_scan", {}))[:80])
    time.sleep(45); stop["run"] = False; p.join(timeout=5)
else:
    print("trigger ->", json.dumps(rpc_call("trigger_onbd_scan", {}))[:80])
    time.sleep(20)
out = bsh("tail -n +%d /var/log/gl-mesh 2>/dev/null | grep -avE 'query firmware|dm:object|WLD-SYNC|AMX' | head -40" % (before + 1), t=40)
print(out if out.strip() else "(no new gl-mesh log lines in window)")
ws = rpc_call("get_wps_status", {})
print("wpslist:", json.dumps(ws.get("wpslist", []) if isinstance(ws, dict) else ws)[:400])
b.close()
print("DONE")



"""Proper reachability + tool survey to 195's admin surface, from Beryl.
 [1] does Beryl have curl/wget? busybox wget POST support?
 [2] Lua socket/http availability (ltnet, luasocket) - for a raw /rpc client
 [3] raw TCP connect to 195:80 (Lua) - is the web up at all?
 [4] busybox wget GET of 195:80 (title) + POST /rpc challenge
 [5] last 60s: any i1905 RX from 195 on Beryl (is its agent active?)
"""
import os, sys, json, hashlib
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] HTTP tools on Beryl ==")
print("curl: %s" % bsh("command -v curl || echo NONE"))
print("wget: %s" % bsh("command -v wget || echo NONE"))
print("wget POST flag: %s" % bsh("wget --help 2>&1 | grep -aiE 'post|data' | head -3"))

print("== [2] Lua socket/http ==")
for mod in ("socket","ltnet","luasec","http","resty.http"):
    print("  %-10s : %s" % (mod, bsh("lua -e \"local o=pcall(require,'%s');print(o and 'ok' or 'no')\"" % mod, t=20)))

print("== [3] raw TCP connect 195:80 via Lua ==")
TCP = r"""
local o, sk = pcall(require, "socket")
if o and sk and sk.connect then
  local s = sk.connect("192.168.8.195", 80)
  if s and s ~= false then
    print("TCP 80 CONNECTED handle=" .. tostring(s))
    pcall(function() sk.close(s) end)
  else
    print("TCP 80 connect -> " .. tostring(s))
  end
else
  print("no luasocket; trying ltnet")
  local ok2, ltnet, e2 = pcall(require, "ltnet")
  print("ltnet ok=" .. tostring(ok2))
  if ok2 then
    local okc, c, ec = pcall(ltnet.connect, {host="192.168.8.195", port=80})
    print("ltnet.connect -> ok=" .. tostring(okc) .. " err=" .. tostring(ec))
  end
end
print("TCP_DONE")
"""
print(bsh("echo '%s' > /tmp/_t.lua && lua /tmp/_t.lua 2>&1; rm -f /tmp/_t.lua" % TCP, t=30))

print("== [4] busybox wget GET + POST to 195 ==")
print("GET / : %s" % bsh("wget -q -T 5 -O - 'http://192.168.8.195/' 2>&1 | head -c 300", t=25))
print("POST challenge : %s" % bsh("wget -q -T 5 -O - --post-data='{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"challenge\",\"params\":{\"username\":\"admin\"}}' -H 'Content-Type: application/json' 'http://192.168.8.195/rpc' 2>&1 | head -c 400", t=25))

print("== [5] i1905 RX from 195, last 60s ==")
import time
print(bsh("awk -v t=$(date -d '60 sec ago' '+%Y/%m/%d %H:%M:%S') '$0>=t' /var/log/i1905d.log 2>/dev/null | grep -a 'RX src: e0:1f\\|TX src: 94.*ifname' | tail -8", t=30))
print("total e0:1f RX lines ever: %s" % bsh("grep -ac 'RX src: e0:1f' /var/log/i1905d.log 2>/dev/null", t=20))
b.close()
print("DONE")

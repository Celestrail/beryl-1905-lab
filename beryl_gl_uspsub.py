"""beryl_gl_uspsub.py - READ-ONLY + standalone test (no gl-mesh/WLD restarts).
 [1] WLD log lines since 13:35 (server-side view of gl-mesh's USP subscribes)
 [2] standalone: does a fresh process's core.subscribe('WiFi.', usp) activate? what is error 2?
 [3] also try subscribing to 'WiFi' variants + a COM path over USP to isolate
 [4] guard + health
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=60):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] WLD log since 13:35 (server view of client USP activity) ==")
print(R("awk '/2026\/12\/07 1[34]:/' /var/log/gl-mesh-wld | grep -avE 'beaming|TX src' | tail -30; echo ---sup---; tail -12 /var/log/gl-wldsup.log 2>/dev/null", t=30)[0])

print("\n== [2] standalone USP subscribe tests (fresh process, ~12s) ==")
test = r'''
package.path="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.lua;/usr/local/lib/lua/5.4/?/init.lua;"..package.path
package.cpath="/opt/mtkmesh/island/usr/local/lib/lua/5.4/?.so;/usr/local/lib/lua/5.4/?/init.so;"..package.cpath
local eco=require 'eco'
local core=require 'gl.mesh.amx.core'
local amx=require 'gl.mesh.amx'
print('[T] loading backends')
local l1,f1=core.load_backend_dir('/usr/bin/mods/amxb/')
local l2,f2=core.load_backend_dir('/usr/bin/mods/usp/')
print('[T] amxb loaded=%s failures=%s | usp loaded=%s failures=%s', tostring(l1),tostring(f1),tostring(l2),tostring(f2))
-- connect usp
local fd,err=core.connect('usp:/var/run/pwhm_usp.sock')
print('[T] connect usp fd=%s err=%s', tostring(fd), tostring(err))
-- raw core.subscribe with event_types 1 (change) - like gl-mesh does
local cid,e2=core.subscribe('usp:/var/run/pwhm_usp.sock','WiFi.',nil,1,nil)
print('[T] core.subscribe WiFi. et=1 -> cid=%s err=%s', tostring(cid), tostring(e2))
-- also try et default (nil), filter variations
local cid2,e3=core.subscribe('usp:/var/run/pwhm_usp.sock','WiFi.',nil,nil,nil)
print('[T] core.subscribe WiFi. et=nil -> cid=%s err=%s', tostring(cid2), tostring(e3))
-- try subscribing to a known live COM object over USP? (COM objects live on ubus, but ODL alias exposes them; test one)
local cid3,e4=core.subscribe('usp:/var/run/pwhm_usp.sock','X_PRPLWARE-COM_WiFiController.Network.Device.',nil,1,nil)
print('[T] core.subscribe COM.Dev (usp) -> cid=%s err=%s', tostring(cid3), tostring(e4))
if cid then
  print('[T] now waiting 5s for events on cid='..tostring(cid))
  eco.run(function()
    eco.time.sleep(5)
  end)
end
-- read back an event if any
local n,ev=core.next_event()
print('[T] next_event -> n=%s method=%s', tostring(n), tostring(ev and ev.method or ev))
print('[T] done, exiting cleanly')
os.exit(0)
'''
import json
stdin, stdout, _ = b.client.exec_command("cat > /tmp/uspsub_test.lua")
stdin.write(test.encode()); stdin.channel.shutdown_write()
time.sleep(1)
out = R("cd / && LD_LIBRARY_PATH=/opt/mtkmesh/island/lib:/opt/mtkmesh/island/usr/lib:/opt/mtkmesh/island/usr/local/lib:/usr/lib /usr/bin/eco /tmp/uspsub_test.lua 2>&1", t=40)[0]
print(out)

print("\n== [3] gl-mesh current state (WiFi sub still retrying? any activation?) ==")
print(R("grep -a '24958' /var/log/gl-mesh | grep -aE 'WiFi|usp|WLD-SYNC|query|on_wld' | tail -12", t=25)[0])
print(R("ubus call gl-mesh status 2>&1 | grep -a 'initialized'", t=20)[0])

print("\n== [4] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=20)[0])
print("\nDONE-USPSUB (what does a fresh client's WiFi. subscribe do? same err 2? which paths activate?)")
b.close()

"""beryl_gl_cutover.py - THE CUT-OVER.
Renames GL daemons' procd instances to GL-native names (device-info/wld/i1905d/gl-mesh)
so gl-mesh's proc_running('wld') -> on_wld_started -> subscribe_wld (WiFi sub) fires.
Then one controlled WLD-kill handshake so WLD's boot-time 'initialized' event lands
on gl-mesh's live WiFi subscription. Crash-guarded throughout; 195 stays L2-blocked.

Gates: abort at G3 if not all instances running:true; print diagnostics at G5 if not flipped.
"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=60):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

NEW_INIT = r'''#!/bin/sh /etc/rc.common
START=99
STOP=10
USE_PROCD=1
W=/opt/mtkmesh
start_service() {
    procd_open_instance device-info
    procd_set_param command $W/run-amxrt.sh
    procd_set_param env ModelName=$(cat /proc/gl-hw-info/model 2>/dev/null) SerialNumber=$(cat /proc/gl-hw-info/device_mac 2>/dev/null)
    procd_set_param respawn 3600 5 5
    procd_close_instance
    sleep 3
    procd_open_instance wld
    procd_set_param command $W/run-wld.sh
    procd_set_param env PRPLMESH_DIR=/opt/prplmesh
    procd_set_param respawn 3600 5 5
    procd_close_instance
    sleep 3
    procd_open_instance i1905d
    procd_set_param command $W/run-i1905d.sh
    procd_set_param respawn 3600 5 5
    procd_close_instance
    sleep 4
    procd_open_instance gl-mesh
    procd_set_param command $W/run-glmesh.sh
    procd_set_param respawn 3600 5 5
    procd_close_instance
}
stop_service() {
    procd_kill_instance_all 2>/dev/null
    pkill -f 'mtkmesh/island/usr/sbin' 2>/dev/null
    pkill -f 'mtkmesh/island/usr/bin/amxrt' 2>/dev/null
}
'''

def guard():
    return R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0]

print("== G0 state + guard ==")
print(R("ps|grep -aE 'run-(wld|i1905d|glmesh|amxrt)|boot_(wld|i1905d|glmesh)|island/usr/bin/amxrt'|grep -av awk|grep -av grep", t=25)[0])
print("guard:", guard())
R("cp /etc/init.d/gl-mesh /etc/init.d/gl-mesh.bak-cutover-20261207", t=15)
R("chmod +x /opt/mtkmesh/run-amxrt.sh /opt/mtkmesh/run-wld.sh /opt/mtkmesh/run-i1905d.sh /opt/mtkmesh/run-glmesh.sh", t=15)
print("init.d backed + run scripts +x done")

print("\n== G1 write new init.d ==")
stdin, stdout, _ = b.client.exec_command("cat > /etc/init.d/gl-mesh")
stdin.write(NEW_INIT.encode()); stdin.channel.shutdown_write()
stdin.flush(); time.sleep(1)
print(R("head -5 /etc/init.d/gl-mesh; echo ...; grep -ac procd_open_instance /etc/init.d/gl-mesh; echo ---names---; grep -ao 'procd_open_instance [a-z-]*' /etc/init.d/gl-mesh", t=20)[0])

print("\n== G2 stop service + kill ALL manual mtkmesh GL daemons ==")
print(R("/etc/init.d/gl-mesh stop 2>&1; sleep 2; pkill -f 'run-wld.sh' 2>/dev/null; pkill -f 'run-i1905d.sh' 2>/dev/null; pkill -f 'run-glmesh.sh' 2>/dev/null; pkill -f 'run-amxrt.sh' 2>/dev/null; pkill -f 'mtkmesh/island/usr/sbin' 2>/dev/null; pkill -f 'mtkmesh/island/usr/bin/amxrt' 2>/dev/null; sleep 2; echo ---remaining---; ps|grep -aE 'run-(wld|i1905d|glmesh|amxrt)|boot_(wld|i1905d|glmesh)|island/usr/bin/amxrt'|grep -av awk|grep -av grep; echo ---end---", t=40)[0])

print("\n== G3 start service; poll registry ==")
print(R("/etc/init.d/gl-mesh start 2>&1; echo started", t=30)[0])
ok = False
for i in range(6):
    time.sleep(8)
    out = R("ubus call service list 2>/dev/null | awk '/\"gl-mesh\"/{f=1} f' | head -40", t=30)[0]
    running = out.count('"running": true')
    print("  t+%ds running:true x%d" % ((i+1)*8, running), out.count('"running": false') and (" (false x%d)" % out.count('"running": false')) or "")
    if running >= 4:
        ok = True
        print(out)
        break
if not ok:
    print("G3 FAILED - not all instances running. Abort; state left at service-started. Manual pids can be re-setsid'd from earlier knowledge if needed.")
    print("guard:", guard())
    print("DONE-CUTOVER-ABORT")
    sys.exit(0)

print("\n== G4 wait gl-mesh core ready + check for WiFi (WLD) subscription ==")
found_wifi_sub = False
for i in range(8):
    time.sleep(5)
    st = R("ubus call gl-mesh status 2>&1 | grep -a 'initialized'", t=20)[0]
    tail = R("grep -a 'gl-mesh\\[' /var/log/gl-mesh | tail -6", t=20)[0]
    print("  poll%d: %s" % (i, st.strip()))
    if "create subscription 2" in tail or "path WiFi" in tail:
        found_wifi_sub = True
        print("  >>> WIFI SUB OBSERVED:\n" + tail)
        break
print("G4 wifi-sub-observed:", found_wifi_sub)

print("\n== G5 handshake: kill WLD eco (its run-wld.sh loop or procd respawns it) -> boot-time Initialized event -> live WiFi sub ==")
weco = R("ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' '", t=15)[0].strip()
print("wld eco pids:", weco)
for p in weco.split():
    R("kill %s 2>/dev/null" % p, t=10)
time.sleep(3)
# if the supervisor loop respawned a NEW eco, confirm wld back up
wnew = R("ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' '", t=15)[0].strip()
print("wld eco now:", wnew)
flipped = False
for i in range(10):
    time.sleep(5)
    st = R("ubus call gl-mesh status 2>&1 | grep -a 'initialized'", t=20)[0].strip()
    print("  poll%d: %s" % (i, st))
    if '"initialized": true' in st:
        flipped = True
        break
if not flipped:
    print("G5 NOT flipped yet. Log tail + subscription lines for next step:")
    print(R("grep -aE 'create subscription|WiFi|WLD-SYNC|query|on_wld' /var/log/gl-mesh | tail -20", t=20)[0])

print("\n== G6 verification ==")
if flipped:
    print(R("ubus call gl-mesh get_topology 2>&1 | head -40", t=30)[0])
print(R("ubus call gl-mesh status 2>&1 | grep -aE 'initialized|onbd_code|remain' | head -4", t=20)[0])
print("guard:", guard())
print(R("ps|grep -aE 'run-(wld|i1905d|glmesh|amxrt)|boot_(wld|i1905d|glmesh)|island/usr/bin/amxrt'|grep -av awk|grep -av grep; cat /proc/loadavg", t=25)[0])
print("\nDONE-CUTOVER flipped=%s" % flipped)
b.close()

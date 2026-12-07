"""Full 4-stage chain: devinfo -> WLD -> i1905d -> gl-mesh (per vendor init.d/gl-mesh). WLD = the missing
X_PRPLWARE-COM_WiFiController AMX object provider. 195 stays L2-blocked (crash guard) throughout.
[0] re-block 195 + verify + bad-arg baseline
[1] cat island amxrt wrapper + existing run-devinfo.sh/run-wld.sh (learn correct invocation)
[2] (re)write devinfo/wld launchers if malformed (boot form: cd /, PATH=/opt/mtkmesh/bin, island LD, env vars)
[3] ordered launch: devinfo(10s) -> wld(20s) -> i1905d(20s) -> gl-mesh(45s); per-stage alive + log tail
[4] VERIFY: ubus X_PRPLWARE objects present? wifi-ctrl sub-errors stopped? gl-mesh status initialized/get_topology/onbd_code
[5] crash guard (bad-arg delta) + health"""
import os, sys, time, re
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH
I = "/opt/mtkmesh/island"
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")

def run(c, t=200, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

def cat(path, content):
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    std, out, err = c.exec_command("cat > %s" % path, timeout=40)
    std.write(content.encode()); std.flush(); std.channel.shutdown_write()
    rc = out.channel.recv_exit_status(); c.close(); return rc

LDL = "export LD_LIBRARY_PATH=%s/lib:%s/usr/lib:%s/usr/local/lib:/usr/lib" % (I, I, I)
ENVDEV = "export ModelName=$(cat /proc/gl-hw-info/model 2>/dev/null) SerialNumber=$(cat /proc/gl-hw-info/device_mac 2>/dev/null)"
ENVWLD = "export PRPLMESH_DIR=/opt/prplmesh"

print("== [0] re-block 195 (crash guard) ==")
print("state:", run("/usr/sbin/nft.real list tables 2>/dev/null | grep -a gl_195block || echo NOT-BLOCKED", t=30)[:100])
if "NOT-BLOCKED" in run("/usr/sbin/nft.real list tables 2>/dev/null | grep -a gl_195block || echo NOT-BLOCKED", t=30):
    print(run("/usr/sbin/nft.real add table inet gl_195block; /usr/sbin/nft.real add chain inet gl_195block filter_input; "
              "/usr/sbin/nft.real add chain inet gl_195block filter_fwd; "
              "/usr/sbin/nft.real add rule inet gl_195block filter_input ether saddr { MAC_24, MAC_26 } drop; "
              "/usr/sbin/nft.real add rule inet gl_195block filter_fwd ether saddr { MAC_24, MAC_26 } drop; "
              "echo 'nft delete table inet gl_195block' > /tmp/_undo195.sh; chmod +x /tmp/_undo195.sh; echo RE-BLOCKED", t=60)[:200])
print("bad-arg baseline:", run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=30) or "0")
# dedupe all GL instances first (file killer)
KILL = """#!/bin/sh
for p in $(ps | grep -aE 'boot_[gi]|amxrt|/usr/bin/eco /opt/mtkmesh' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; done
sleep 1; ps | grep -aE 'boot_[gi]|amxrt' | grep -av grep || echo ALL-KILLED
"""
print("killer rc=", cat("/tmp/_killgl.sh", KILL), "->", run("sh /tmp/_killgl.sh", t=60)[:200])

print("\n== [1] learn the AMX invocation ==")
amxcat = run("head -60 " + I + "/usr/bin/amxrt", t=30)
print("amxrt wrapper:", amxcat[:1500])
dev = run("cat /opt/mtkmesh/run-devinfo.sh 2>/dev/null || echo MISSING", t=30)
wld = run("cat /opt/mtkmesh/run-wld.sh 2>/dev/null || echo MISSING", t=30)
print("run-devinfo.sh:", dev[:300])
print("run-wld.sh:", wld[:300])
print("etc/amx device-info + wld:", run("ls /etc/amx/device-info/ /etc/amx/wld/ 2>/dev/null | head -20", t=30)[:400])

print("\n== [2] (re)write devinfo/wld launchers if malformed ==")
def oklauncher(s):
    return ("exec" in s) and ("MISSING" not in s) and ("amxrt" in s or "eco" in s)
if not oklauncher(dev):
    # derive cmd from amxrt usage if visible; else default to amxrt <odl-dir>
    m = re.search(r'[Uu]sage:[^\n]*', amxcat)
    print("amxrt usage:", (m.group(0) if m else "(none found -> default form)"))
    CMD_DEV = I + "/usr/bin/amxrt /etc/amx/device-info"
    CMD_WLD = I + "/usr/bin/amxrt /etc/amx/wld"
    LA_DEV = "#!/bin/sh\ncd /\nexport PATH=/opt/mtkmesh/bin:$PATH\n" + LDL + "\n" + ENVDEV + "\nexec " + CMD_DEV + "\n"
    LA_WLD = "#!/bin/sh\ncd /\nexport PATH=/opt/mtkmesh/bin:$PATH\n" + LDL + "\n" + ENVWLD + "\nexec " + CMD_WLD + "\n"
    print("rewrote devinfo rc=", cat("/opt/mtkmesh/run-devinfo.sh", LA_DEV), "wld rc=", cat("/opt/mtkmesh/run-wld.sh", LA_WLD))
    print("new devinfo:", run("cat /opt/mtkmesh/run-devinfo.sh; echo ==; cat /opt/mtkmesh/run-wld.sh", t=30)[:500])
else:
    print("launchers already exec-form; using as-is")
run("chmod 755 /opt/mtkmesh/run-devinfo.sh /opt/mtkmesh/run-wld.sh /opt/mtkmesh/run_i1905d.sh /opt/mtkmesh/run_glmesh.sh", t=30)

print("\n== [3] ordered launch: devinfo -> wld -> i1905d -> gl-mesh ==")
print("[3a] devinfo:", run("setsid sh /opt/mtkmesh/run-devinfo.sh >/var/log/gl-devinfo.log 2>&1 </dev/null & sleep 10; "
      "ps | grep -a 'run-devinfo\\|amxrt' | grep -av grep | head -3 || echo DEAD; tail -12 /var/log/gl-devinfo.log", t=60)[:900])
print("[3b] wld:", run("setsid sh /opt/mtkmesh/run-wld.sh >/var/log/gl-wld.log 2>&1 </dev/null & sleep 20; "
      "ps | grep -aE 'run-wld|amxrt' | grep -av grep | head -3 || echo DEAD; tail -14 /var/log/gl-wld.log", t=90)[:1200])
print("[3c] i1905d:", run("setsid sh /opt/mtkmesh/run_i1905d.sh >/var/log/gl-i1905d.log 2>&1 </dev/null & sleep 20; "
      "ps | grep -a 'boot_i1905d' | grep -av grep | head -2 || echo DEAD; tail -6 /var/log/gl-i1905d.log; "
      "tail -4 /var/log/i1905d.log 2>/dev/null", t=90)[:1000])
print("[3d] gl-mesh:", run("setsid sh /opt/mtkmesh/run_glmesh.sh >/var/log/gl-mesh-run.log 2>&1 </dev/null & sleep 45; "
      "ps | grep -a 'boot_glmesh' | grep -av grep | head -2 || echo DEAD; "
      "echo --wifi-ctrl-errs-total--; grep -ac 'subscription activation failed' /var/log/gl-mesh; "
      "tail -20 /var/log/gl-mesh", t=180)[:2400])

print("\n== [4] VERIFY: WiFiController object + gl-mesh init ==")
print("ubus X_PRPLWARE objects:", run("ubus list 2>/dev/null | grep -aiE 'prplware|X_PRPL|wld' | head -10 || echo NONE-YET", t=40)[:400])
print("wld log tail:", run("tail -12 /var/log/gl-wld.log 2>/dev/null", t=30)[:600])
sub_new = int((run("tail -300 /var/log/gl-mesh | grep -ac 'subscription activation failed'", t=30) or "0"))
print("wifi-ctrl errors in last 300 lines:", sub_new)
st = run("ubus call gl-mesh status 2>&1 | head -50", t=60)
ini = re.search(r'"initialized"\s*:\s*(\w+)', st or "")
cod = re.search(r'"code"\s*:\s*"(\d+)"', st or "")
print("initialized:", ini.group(1) if ini else "?", "| onbd code:", cod.group(1) if cod else "(none)")
print("get_topology:", run("ubus call gl-mesh get_topology 2>&1 | head -30", t=60)[:900])

print("\n== [5] crash guard + health ==")
now = int((run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=30) or "0"))
print("bad-arg:", now, "(was 0 at [0])")
print("gl_195block:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo MISSING", t=30)[:80])
print("procs total eco/amxrt:", run("ps | grep -aE 'eco|amxrt' | grep -av grep | wc -l", t=30)[:40])
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:220])
print("\nDONE-4STAGE (WiFiController object up + initialized:true + get_topology = 195 join window; else name the exact wld/devinfo error)")



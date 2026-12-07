"""AMX backend link + gl-mesh relaunch: i1905d already up; gl-mesh just needs /usr/bin/mods/{amxb,usp} populated.
[0] island bin/mods recon (what amxb/usp/ubus contain)
[1] symlink island mods -> /usr/bin/mods (create-if-missing; fill the empty amxb/usp I made)
[2] verify: ls /usr/bin/mods/*; is amxb a real module? (file type)
[3] kill + relaunch gl-mesh (boot form); 45s: 'no AMX backend' lines stop? initialized:true? onbd_code? topology?
[4] i1905d still alive? its RX lines (any 195 frames yet)?
[5] crash guard + health
TRIM-LEDGER += /usr/bin/mods symlinks (island bin/mods)"""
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

print("== [0] island bin/mods recon ==")
print(run("find " + I + "/bin/mods -maxdepth 2 | head -30; echo --types--; "
          "for f in " + I + "/bin/mods/amxb " + I + "/bin/mods/usp " + I + "/bin/mods/ubus; do "
          "echo \"--- $f\"; ls -la $(dirname $f) 2>/dev/null | grep -a $(basename $f) | head -3; done", t=40)[:1500])
print("bin/mods/amxb contents:", run("ls -la " + I + "/bin/mods/amxb/ 2>/dev/null | head -12", t=30)[:500])
print("bin/mods/usp contents:", run("ls -la " + I + "/bin/mods/usp/ 2>/dev/null | head -12", t=30)[:500])
print("bin/mods/ubus contents:", run("ls -la " + I + "/bin/mods/ubus/ 2>/dev/null | head -12", t=30)[:500])

print("\n== [1] link island mods into /usr/bin/mods (fill empty dirs) ==")
cmd = ("for d in amxb usp ubus; do if [ -d " + I + "/bin/mods/$d ]; then "
       "  if [ -d /usr/bin/mods/$d ] && [ -z \"$(ls -A /usr/bin/mods/$d 2>/dev/null)\" ]; then "
       "    cp -a " + I + "/bin/mods/$d/. /usr/bin/mods/$d/ && echo COPIED-$d; "
       "  elif [ -d /usr/bin/mods/$d ]; then echo HAVE-$d; "
       "  else ln -s " + I + "/bin/mods/$d /usr/bin/mods/$d && echo LINK-$d; fi; fi; done; "
       "echo --result--; ls -la /usr/bin/mods/ ; for d in amxb usp ubus; do echo \"--- /usr/bin/mods/$d\"; ls /usr/bin/mods/$d 2>/dev/null | head -5; done")
print(run(cmd, t=40)[:1500])

print("\n== [2] what's an amxb module (real ELF?) ==")
print(run("f=$(ls /usr/bin/mods/amxb/* 2>/dev/null | head -1); echo sample=$f; file $f 2>/dev/null | head -1; "
          "LD_LIBRARY_PATH=" + I + "/lib:" + I + "/usr/lib:/usr/lib ldd $f 2>&1 | head -8", t=40)[:700])

print("\n== [3] relaunch gl-mesh; watch AMX backend load + init ==")
print(run("pkill -f 'boot_glmesh' 2>/dev/null; pkill -f 'island/usr/sbin/gl-mesh' 2>/dev/null; sleep 2; "
          "setsid sh /opt/mtkmesh/run_glmesh.sh >/var/log/gl-mesh-run.log 2>&1 </dev/null & sleep 45; "
          "echo --alive--; ps | grep -aE 'boot_glmesh' | grep -av grep | head -2 || echo DEAD; "
          "echo --runlog--; tail -6 /var/log/gl-mesh-run.log 2>/dev/null; "
          "echo --meshlog--; tail -25 /var/log/gl-mesh", t=180)[:3000])
st = run("ubus call gl-mesh status 2>&1 | head -70", t=60)
ini = re.search(r'"initialized"\s*:\s*(\w+)', st or "")
cod = re.search(r'"code"\s*:\s*"(\d+)"', st or "")
print("initialized:", ini.group(1) if ini else "?", "| onbd code:", cod.group(1) if cod else "(none)")
print("get_topology:", run("ubus call gl-mesh get_topology 2>&1 | head -30", t=60)[:1000])
print("enable_wps test:", run("ubus call gl-mesh enable_wps '{\"type\":\"pbc\",\"dst\":\"all\"}' 2>&1 | head -5; "
      "ubus call gl-mesh trigger_onbd_scan '{\"type\":\"pbc\"}' 2>&1 | head -3", t=60)[:500])

print("\n== [4] i1905d RX activity (any 195 frames?) ==")
print(run("tail -20 /var/log/i1905d.log 2>/dev/null; echo --alive--; ps | grep -a 'boot_i1905d' | grep -av grep | head -2 || echo I19-DEAD", t=40)[:1600])

print("\n== [5] crash guard + health ==")
now = int((run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=40) or "0"))
print("bad-arg:", now)
if now > 0:
    print(run("/usr/sbin/nft.real add table inet gl_195block; /usr/sbin/nft.real add chain inet gl_195block filter_input; "
              "/usr/sbin/nft.real add chain inet gl_195block filter_fwd; "
              "/usr/sbin/nft.real add rule inet gl_195block filter_input ether saddr { MAC_24, MAC_26 } drop; "
              "/usr/sbin/nft.real add rule inet gl_195block filter_fwd ether saddr { MAC_24, MAC_26 } drop; "
              "echo 'nft delete table inet gl_195block' > /tmp/_undo195.sh; echo RE-BLOCKED", t=60))
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:220])
print("\nDONE-AMX (initialized:true + get_topology works + enable_wps OK = 195 adoption: unblock w/ guard, PBC, watch add-nodes)")



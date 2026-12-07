"""beryl_gl_usplink.py - READ-ONLY, tight. Name the missing end of the DM link.
 WLD logs 'initialized change event sent' but gl-mesh's amx_get_dm(WiFi->Initialized) returns empty.
 DM path: gl-mesh --amxb-ubus--> ubus.sock --> amxrt(hosts mod-dmproxy/dmext) --> pwhm_usp.sock --> WLD(DM server).
 [0] guard + pids
 [1] pwhm_usp.sock: listener vs clients (which pid holds which end; is amxrt connected to it?)
 [2] amxrt fds: connected to pwhm_usp.sock? which DM backend modules did it load (mod-dmproxy present in its dir)?
 [3] gl-mesh fds: does gl-mesh DM-read via ubus (amxrt) - is it connected to pwhm_usp.sock at all?
 [4] is mod-dmproxy.so/mod-dmext.so actually present where wld.odl's backend-dir points (/usr/bin/mods/amxb|usp)?
 [5] guard + health
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=90):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc
def pids(pat):
    out,_ = R("ps | grep " + repr(pat) + " | grep -av grep | awk '{print $1}' | tr '\\n' ' '", t=30)
    return [p for p in out.split() if p.strip().isdigit()]

print("== [0] guard ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=40)[0])
amx = pids("island/usr/bin/amxrt"); wld = pids("boot_wld"); gl = pids("boot_glmesh")
print("amxrt:", amx, "wld:", wld, "gl:", gl)

print("\n== [1] pwhm_usp.sock: who's on each end ==")
print(R("ls -la /var/run/pwhm_usp.sock 2>/dev/null; echo ---unix-table---; "
        "grep -ai 'pwhm_usp' /proc/net/unix 2>/dev/null; "
        "echo ---which-pids-have-pwhm---; for p in $(echo $* 2>/dev/null); do :; done; "
        "for p in $(ps -e -o pid= 2>/dev/null); do "
        "  if ls -l /proc/$p/fd 2>/dev/null | grep -aq pwhm_usp; then echo \"pid $p holds pwhm_usp\"; "
        "  cat /proc/$p/cmdline 2>/dev/null | tr '\\0' ' '; echo; fi; done", t=60)[0])

print("\n== [2] amxrt DM-backend + usp connection ==")
for p in amx:
    print("amxrt %s fds:" % p, R("ls -l /proc/%s/fd 2>/dev/null | grep -aiE 'usp|pwhm|ubus|socket' | head -12" % p, t=30)[0])
print("amxrt backend-dir contents:", R("ls -la /usr/bin/mods/amxb/ /usr/bin/mods/usp/ 2>/dev/null; "
      "echo ---amxrt-cmdline---; cat /proc/%s/cmdline 2>/dev/null | tr '\\0' ' '; echo" % (amx[0] if amx else "0"), t=40)[0])

print("\n== [3] gl-mesh fds: DM-read transport ==")
for p in gl:
    print("gl-mesh %s fds (usp/pwhm/ubus):" % p, R("ls -l /proc/%s/fd 2>/dev/null | grep -aiE 'usp|pwhm|ubus|socket' | head -12" % p, t=30)[0])

print("\n== [4] are the DM backend .so actually present in wld.odl backend-dir? ==")
print(R("echo ---amxb---; ls -la /usr/bin/mods/amxb/*.so 2>/dev/null; echo ---usp---; ls -la /usr/bin/mods/usp/*.so 2>/dev/null; "
        "echo ---dm modules---; find /usr/lib/amx /usr/bin/mods -name 'mod-dm*.so' 2>/dev/null; "
        "echo ---wld.odl-backend-dir---; grep -a 'backend-dir' /etc/amx/wld/wld.odl", t=40)[0])

print("\n== [5] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=40)[0])
print("\nDONE-USPLINK (amxrt-on-pwhm + mod-dm present = link complete; missing end named = the single bridge)")
b.close()

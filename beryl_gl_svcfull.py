"""beryl_gl_svcfull.py - READ-ONLY. Full gl-mesh service block + service add payload probe."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def R(cmd, t=45):
    rc, o, e = b.run(cmd, timeout=t)
    return o + (("|ERR:" + e) if e.strip() else ""), rc

print("== [0] guard ==")
print(R("echo gl=$(ps|grep -a boot_glmesh|grep -av grep|awk '{print $1}'|tr '\\n' ' ') wld=$(ps|grep -a boot_wld|grep -av grep|awk '{print $1}'|tr '\\n' ' ') 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh)", t=25)[0])

print("\n== [1] FULL gl-mesh service block from registry ==")
print(R("ubus call service list 2>/dev/null | awk '/\"gl-mesh\"/{f=1} f{print} /},?$/{if(f && depth) } ' | head -50; echo ---python-less alt: dump to file then slice---; ubus call service list 2>/dev/null > /tmp/svclist.json; grep -n 'gl-mesh' /tmp/svclist.json", t=40)[0])

print("\n== [2] gl-mesh block via sed range ==")
print(R("s=$(grep -n '\"gl-mesh\"' /tmp/svclist.json | head -1 | cut -d: -f1); e=$((s+30)); sed -n \"${s},${e}p\" /tmp/svclist.json", t=20)[0])

print("\n== [3] service add: minimal probe (will REMOVE probe instance immediately) ==")
print(R("ubus call service add '{\"name\":\"gl-mesh\",\"instance\":\"zz_probe\",\"command\":[\"true\"]}' 2>&1 | head -5; echo ---verify---; ubus call service list 2>/dev/null | grep -a -A3 zz_probe; echo ---delete---; ubus call service delete '{\"name\":\"gl-mesh\",\"instance\":\"zz_probe\"}' 2>&1 | head -3; echo ---gone?---; ubus call service list 2>/dev/null | grep -ac zz_probe", t=40)[0])

print("\n== [4] guard + health ==")
print(R("echo 195-blocked=$(nft list tables 2>/dev/null|grep -ac gl_195block) badarg=$(grep -ac 'bad argument #2' /var/log/gl-mesh); cat /proc/loadavg", t=20)[0])
print("\nDONE-SVCFULL")
b.close()

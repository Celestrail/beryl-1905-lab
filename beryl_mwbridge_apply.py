"""APPLY the mesh-UI bridge (COPY ONLY, no engine/no UCI/no apply.sh).
  1) snapshot /www -> /tmp/beryl-meshbridge-baseline.txt (rollback)
  2) copy island mesh view chunk + 7 i18n into /www
  3) verify: files present + served 200 via nginx :80 (the path the SPA actually uses)
Rollback: /tmp/beryl-meshbridge-rollback.sh (deletes exactly the files we added)."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=120):
    rc, out, err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:300])

SRCV = "/opt/mtkmesh/island/www/views/gl-sdk4-ui-mesh.common.js.gz"
SRCD = "/opt/mtkmesh/island/www/i18n"

print("### 0) sanity: island source files exist")
q("ls -la " + SRCV + "; echo '--- island i18n ---'; ls " + SRCD + "/gl-sdk4-ui-mesh.*.json", "source check")

print("\n### 1) snapshot /www (rollback baseline + generated rollback script)")
snap_cmds = [
    "echo '## baseline view/i18n counts ##'; ls /www/views | wc -l; ls /www/i18n | wc -l",
    "echo '## write baseline + rollback script to /tmp ##'",
    "ls /www/views > /tmp/beryl-meshbridge-baseline-views.txt",
    "ls /www/i18n > /tmp/beryl-meshbridge-baseline-i18n.txt",
    "rm -f /tmp/beryl-meshbridge-rollback.sh",
    "printf '#!/bin/sh\\n# rollback the mesh-UI bridge\\n' > /tmp/beryl-meshbridge-rollback.sh",
    "printf 'rm -f /www/views/gl-sdk4-ui-mesh.common.js.gz\\n' >> /tmp/beryl-meshbridge-rollback.sh",
]
langs = ["de", "en", "es", "it", "ja", "zh-cn", "zh-tw"]
for L in langs:
    snap_cmds.append("printf 'rm -f /www/i18n/gl-sdk4-ui-mesh." + L + ".json\\n' >> /tmp/beryl-meshbridge-rollback.sh")
snap_cmds.append("printf 'echo MESH-BRIDGE-ROLLED-BACK\\n' >> /tmp/beryl-meshbridge-rollback.sh")
snap_cmds.append("chmod +x /tmp/beryl-meshbridge-rollback.sh")
snap_cmds.append("echo '## rollback script now: ##'; cat /tmp/beryl-meshbridge-rollback.sh")
q(" ".join(snap_cmds), "snapshot+rollback script")

print("\n### 2) copy the 8 files island -> /www (cp -a, byte-exact)")
copy_cmds = ["cp -a " + SRCV + " /www/views/gl-sdk4-ui-mesh.common.js.gz && echo 'view chunk copied'"]
for L in langs:
    copy_cmds.append("cp -a " + SRCD + "/gl-sdk4-ui-mesh." + L + ".json /www/i18n/ && echo '  i18n " + L + " ok'")
copy_cmds.append("echo '## sizes now ##'; ls -la /www/views/gl-sdk4-ui-mesh.common.js.gz; ls -la /www/i18n/gl-sdk4-ui-mesh.*.json")
q(" ".join(copy_cmds), "copy files")

print("\n### 3) verify served through nginx :80 (the real SPA fetch path) + i18n")
q(("echo '## chunk via nginx :80 (expect 200) ##'; "
   "curl -s -o /dev/null -w '  /views/gl-sdk4-ui-mesh.common.js -> %{http_code} type=%{content_type} size=%{size_download}\\n' http://192.168.8.1/views/gl-sdk4-ui-mesh.common.js; "
   "echo '## i18n en via :80 ##'; curl -s -o /dev/null -w '  /i18n/gl-sdk4-ui-mesh.en.json -> %{http_code} type=%{content_type}\\n' http://192.168.8.1/i18n/gl-sdk4-ui-mesh.en.json"), "served check")

b.close()
print("\nDONE. If menu still hidden, the SPA build-manifest is the last gate. Rollback: sh /tmp/beryl-meshbridge-rollback.sh")

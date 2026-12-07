"""FIX: copy the 7 i18n files that were swallowed into echo args last time.
Join with NEWLINES so each cp runs for real. Also (re)generate a clean rollback script
and verify all 8 files on disk + served. No engine/UCI touch."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
LANGS = ["de","en","es","it","ja","zh-cn","zh-tw"]

# newline-joined: every cp actually executes
i18n_cmds = "\n".join(
    "cp -a /opt/mtkmesh/island/www/i18n/gl-sdk4-ui-mesh.%s.json /www/i18n/ && echo 'copied %s'" % (L, L)
    for L in LANGS
)

print("### A) copy the 7 i18n files (newline-joined, each runs)")
rc, out, err = b.run(i18n_cmds, timeout=60)
print(out if out.strip() else "(empty)")
if err.strip(): print("STDERR:", err[:200])

print("\n### B) verify all 8 files present on disk")
rc, out, err = b.run(
    "echo '== view chunk =='; ls -la /www/views/gl-sdk4-ui-mesh.common.js.gz 2>&1; "
    "echo '== i18n (expect 7) =='; ls -la /www/i18n/gl-sdk4-ui-mesh.*.json 2>&1; "
    "echo -n 'i18n count: '; ls /www/i18n/gl-sdk4-ui-mesh.*.json 2>/dev/null | wc -l",
    timeout=40)
print(out if out.strip() else "(empty)")
if err.strip(): print("STDERR:", err[:200])

print("\n### C) regenerate a clean rollback script (explicit, no mangled printf)")
rb_lines = [
    "#!/bin/sh",
    "# rollback the mesh-UI bridge (delete only the 8 files the bridge added)",
    "rm -f /www/views/gl-sdk4-ui-mesh.common.js.gz",
] + ["rm -f /www/i18n/gl-sdk4-ui-mesh.%s.json" % L for L in LANGS] + [
    "echo MESH-BRIDGE-ROLLED-BACK",
]
rc, out, err = b.run("cat > /tmp/beryl-meshbridge-rollback.sh <<'EOF_RB'\n" + "\n".join(rb_lines) + "\nEOF_RB\nchmod +x /tmp/beryl-meshbridge-rollback.sh\necho '--- rollback script ---'\ncat /tmp/beryl-meshbridge-rollback.sh", timeout=40)
print(out if out.strip() else "(empty)")

b.close()
print("\nDONE. On-disk state should now show chunk + 7 i18n. Next: verify in the authenticated browser.")

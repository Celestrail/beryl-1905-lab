"""READ-ONLY recon 6: gl-p2p-daemon config + options, netify nft table, route_policy wiring."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=60):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")

print("## gl-p2p-daemon: is it running? what does it configure?")
q("ps w 2>/dev/null | grep -i 'gl-p2p' | grep -v grep; echo '--- init script ---'; cat /etc/init.d/gl-p2p-daemon 2>/dev/null | head -40 || ls /etc/init.d/ | grep -i p2p", "gl-p2p-daemon process + init")
q("echo '## p2p-related UCI config files'; ls /etc/config/ | grep -iE 'p2p|torrent|route'; echo '--- full gl_p2p (or similar) ---'; for f in gl_p2p p2p gl-p2p; do [ -f /etc/config/$f ] && { echo \"== $f ==\"; cat /etc/config/$f; }; done", "p2p UCI config files")
q("echo '## gl-p2p-daemon option strings'; timeout 10 strings /usr/bin/gl-p2p-daemon 2>/dev/null | grep -iE 'p2p|torrent|track|port|route|wan|wwan|route_policy|enabled|mode' | sort -u | head -40", "gl-p2p-daemon options vocabulary", 90)

print("\n## netify nft table: does it already steer anything?")
q("nft list table inet netify 2>/dev/null | head -60; echo '---'; echo '## dpi_qos_device table'; nft list table inet dpi_qos_device 2>/dev/null | head -30", "netify + qos nft tables")

print("\n## route_policy: full schema (native rule options this build expects)")
q("echo '## full route_policy config (all fields)'; cat /etc/config/route_policy 2>/dev/null; echo '---'; echo '## init.d route_policy'; head -50 /etc/init.d/route_policy 2>/dev/null || ls /etc/init.d/ | grep -iE 'route|policy'", "route_policy config + init")

b.close()
print("\nDONE (read-only recon 6)")

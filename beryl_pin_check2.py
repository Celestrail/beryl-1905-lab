"""READ-ONLY: dump the 7 existing DHCP host pins + check if the box MAC is already one."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=40):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")

q("echo '## all config host sections (name+mac+ip) ##'; cat /etc/config/dhcp 2>/dev/null | grep -A5 'config host' | grep -E 'config host|name|ip|mac|interface|start|stop|clientid' | head -60", "7 host pins content")
q("echo '## is 44:05:3f (the .221 box) ALREADY pinned? ##'; grep -i '44:05:3f' /etc/config/dhcp 2>/dev/null && echo 'YES - already reserved' || echo 'NO - not in host pins'; echo '## uci show dhcp host lines ##'; uci show dhcp 2>/dev/null | grep -E 'host\\[|\\.name|\\.ip|\\.mac' | head -40", "is box MAC already reserved")

b.close()
print("\nDONE")

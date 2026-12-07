import sys, time, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
for i in range(6):
    try:
        b = BerylSSH()
        rc,o,e = b.run('echo UP; uptime | cut -d" " -f3; mount | grep -ac mtk; ls /tmp/transplant 2>/dev/null | head -3; ls /tmp/_harvest.sh 2>/dev/null; ls /tmp/mtk4113.tar 2>/dev/null | wc -c', timeout=30)
        print("OK attempt", i)
        print(o)
        b.close()
        break
    except Exception as ex:
        print("attempt %d: %s" % (i, str(ex)[:60]))
        time.sleep(15)

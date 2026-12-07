"""CONFIRM AdGuardHome state after restart: running? loading clients? DNS answering?
If it's down, restart once more + watch procd respawn."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(c, l, t=90):
    rc,out,err = b.run(c, timeout=t)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, l))
    print(out if out.strip() else "(empty)")
    if err.strip(): print("STDERR:", err[:400])

print("## 1) is AGH running right now? (procd state + pid)")
q("echo '## procd status ##'; procd -s 2>/dev/null | grep -iE 'adguard|AGH' | head; echo '## ps ##'; ps w | grep -F '/usr/bin/AdGuardHome' | grep -v grep; echo '## init.d status ##'; /etc/init.d/adguardhome status 2>&1 | head -3", "AGH running check")

print("\n## 2) if not running, force a start + wait for procd respawn")
q("if ! ps w | grep -F '/usr/bin/AdGuardHome' | grep -v grep; then echo 'AGH DOWN - starting'; /etc/init.d/adguardhome start 2>&1 | head -5; sleep 10; echo '## after start: ##'; ps w | grep -F '/usr/bin/AdGuardHome' | grep -v grep; else echo 'AGH ALIVE'; fi", "AGH start-if-down", 90)

print("\n## 3) does AGH log show it loading the persistent StarHub clients on start?")
q("logread -e 60 2>/dev/null | grep -iE 'AdGuardHome' | grep -iE 'client|start|run|version|http server|dns server|blocking' | tail -15; echo '## AGH version banner (confirms a fresh start happened) ##'; logread -e 60 2>/dev/null | grep -iE 'AdGuardHome.*run|AdGuard Home' | tail -5", "AGH start log")

print("\n## 4) DNS actually answering on 3053 now? (resolve a domain through AGH)")
q("timeout 8 nslookup -server=192.168.8.1 baidu.com 2>/dev/null | head -8 || ( timeout 8 curl -s -o /dev/null -w 'adguard-egress-test via system dns: %{http_code}\\n' http://www.baidu.com 2>/dev/null ); echo '## raw 3053 listening? ##'; (netstat -lun 2>/dev/null | grep ':3053' || ss -uln 2>/dev/null | grep ':3053' || echo 'no 3053 listener found - AGH may still be starting')", "AGH DNS answering")

b.close()
print("\nDONE. REVERT if needed: cp /etc/AdGuardHome/config.yaml.bak-mwanc /etc/AdGuardHome/config.yaml && /etc/init.d/adguardhome restart")

import os, sys, json
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def c(cmd, t=30):
    rc, out, err = b.run(cmd, timeout=t)
    return (out or "").strip()

print("== 195 nonce raw + status ==")
print(c("curl -sk -m 15 -o /tmp/_nz.out -w 'HTTP=%{http_code} size=%{size_download}\\n' 'https://192.168.8.195/login_web_app.cgi?nonce' 2>/dev/null; echo '[body]'; cat /tmp/_nz.out 2>/dev/null | head -c 400", t=30))
print("\n== 195 main raw + status ==")
print(c("curl -sk -m 15 -o /tmp/_mn.out -w 'HTTP=%{http_code}\\n' 'https://192.168.8.195/main_web_app.cgi' 2>/dev/null; cat /tmp/_mn.out 2>/dev/null | head -c 200", t=30))
print("\n== ping 195 ==")
print(c("ping -c 1 -W 2 192.168.8.195 2>&1 | tail -2", t=20))
print("\n== TCP 443 open? ==")
print(c("timeout 5 bash -c '</dev/tcp/192.168.8.195/443' 2>&1 && echo OPEN || echo CLOSED", t=20))
b.close()

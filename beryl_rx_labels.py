import sys
sys.path.insert(0, ".")
from beryl_ssh import BerylSSH
b = BerylSSH()
cmd = (
  "echo '== non-TX i1905d lines (receive-side events, last 25) =='; "
  "grep -av 'TX src' /var/log/i1905d.log | tail -25; "
  "echo; echo '== any line mentioning e0:1f or ac:8f (195/193) =='; "
  "grep -aiE 'e0:1f|ac:8f' /var/log/i1905d.log | tail -8; "
  "echo; echo '== log total + last 3 =='; wc -l /var/log/i1905d.log; tail -3 /var/log/i1905d.log"
)
rc, out, err = b.run(cmd, timeout=40)
print(out if out.strip() else "(empty)")
if err.strip():
    print("ERR:", err[:200])
b.close()
print("DONE")

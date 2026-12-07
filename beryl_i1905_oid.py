import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def run(name, cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    print("==== %s ====" % name)
    print(out if out.strip() else "(empty)")
    if err.strip(): print("ERR:", err[:200])
    print()

# 1) which shared lib implements the i1905 FFI? + its association symbols
run("[1] i1905 FFI lib + symbols",
    "ls -la /usr/lib/lua/ | grep -iE 'i1905|lua'; "
    "for f in $(find /usr/lib -iname '*i1905*' 2>/dev/null); do echo \"== $f ==\"; "
    "strings \"$f\" 2>/dev/null | grep -iE 'assoc|oid|0x1f65|30933|SID|M1|PBC|join' | head -20; done; "
    "nm -D $(find /usr/lib -iname '*i1905*' 2>/dev/null | head -3) 2>/dev/null | grep -iE 'assoc|build|cmd|oid' | head -25")

# 2) OID constant bytes: i1905 root 1.3.6.1.4.1.30933 = 2b 06 01 04 01 79 35
run("[2] search OID prefix bytes in i1905d + FFI lib",
    "for f in /usr/sbin/i1905d $(find /usr/lib -iname '*i1905*' 2>/dev/null); do "
    "echo \"== $f ==\"; grep -ac $'\\x2b\\x06\\x01\\x04\\x01\\x79\\x35' \"$f\" 2>/dev/null; done; "
    "echo '--- context via strings on i1905d around ASSOCIATION ---'; "
    "strings /usr/sbin/i1905d | grep -iE 'assoc|join|sid|pbc' | head -20")

# 3) the i1905d lua handle_1905_msg / association dispatch - readable strings
run("[3] i1905d msg-type names & dispatch",
    "strings /usr/sbin/i1905d | grep -iE 'ASSOCIATION|DISASSOCIATION|TOPOLOGY|NOTIFICATION|CMDU_TYPE|msg_type' | sort -u | head -30; "
    "echo '---'; strings /usr/sbin/i1905d | grep -E '^0x' | head; "
    "echo '--- luac-ish function names ---'; strings /usr/sbin/i1905d | grep -iE 'handle_|watch_link|open_link|cmdu_|learn_' | sort -u | head -30")

# 4) does i1905d have an i1905 OID list constant embedded (the .so the FFI loads)?
run("[4] find FFI .so i1905d actually loads",
    "grep -aE 'require|\\.so' /usr/sbin/i1905d | grep -iE 'i1905|ffi' | head -5; "
    "ldd /usr/sbin/i1905d 2>/dev/null | head; "
    "cat /usr/lib/lua/i1905.lua 2>/dev/null | head -40")

b.close()
print("DONE")

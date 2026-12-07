"""Read my OWN forgotten artifacts from a previous session (the workspace tells the story).
+ confirm i1905d/gl-mesh still alive."""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=30):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== process state ==")
print(bsh("ps -w | grep -aE 'i1905d|gl-mesh|eco' | grep -v grep | head -8"))

print("\n== sizes / types of the code-join artifacts ==")
print(bsh("ls -la /tmp/_auth_* /tmp/_cj195* /tmp/_l195* /tmp/_ck195 /tmp/_mn /tmp/_p4.hex /tmp/_blob.hex /tmp/_s1 2>/dev/null | head -25"))

print("\n== contents: hex artifacts (first 200 chars) ==")
for f in ("_auth_A195_AP_AUTOCONFIGURATION_SEARCH.hex","_auth_A195_PUSH_BUTTON_JOIN_NOTIFICATION.hex",
          "_auth_A193_PUSH_BUTTON_JOIN_NOTIFICATION.hex","_p4.hex","_blob.hex"):
    print("### %s" % f)
    print(bsh("head -c 400 /tmp/%s 2>/dev/null; echo" % f))

print("\n== contents: _cj195* / _ck195 / _l195* / _mn (if lua/shell) ==")
for f in ("_cj195","_cj195k","_cj195p","_ck195","_l195","_l195k","_l195p","_mn","_s1"):
    print("### %s" % f)
    print(bsh("file /tmp/%s 2>/dev/null; head -c 600 /tmp/%s 2>/dev/null; echo" % (f, f)))

b.close()
print("\nDONE")

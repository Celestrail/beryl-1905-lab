"""Read-only: dump the controller-side onboarding Lua to find the code gate."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()
B = "/rom/usr/local/lib/lua/5.4/gl/mesh/"
Q = [
    ("onbd_controller", "cat %sonbd_controller.lua" % B),
    ("onbd", "cat %sonbd.lua" % B),
    ("onbd_agent", "cat %sonbd_agent.lua" % B),
]
for name, cmd in Q:
    rc, out, err = b.run(cmd, timeout=40)
    print("==== %s (rc=%d, %d bytes) ====" % (name, rc, len(out)))
    print(out if len(out) < 6000 else out[:6000] + "\n...[truncated]")
    if err.strip():
        print("ERR:", err[:200])
    print()

b.close()

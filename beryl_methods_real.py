"""Dump the REAL ubus method names for gl-mesh / i1905d / wld / repeater so we stop guessing the WPS-open trigger."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beryl_ssh import BerylSSH  # noqa

b = BerylSSH()

def run(name, cmd, timeout=30):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("==== %s ====" % name)
    print(out if out.strip() else "(empty)")
    print()
    return out

# ubus exposes each object's method map via the descriptor when you 'call' with no method
for obj in ["gl-mesh", "i1905d", "repeater", "wld",
            "X_PRPLWARE-COM_WiFiController.Network.Device.IEEE1905Security"]:
    print("######## %s ########" % obj)
    print("ubus call '%s'" % obj, "->", end="")
    rc, out, _ = b.run("ubus call '%s' 2>&1 | tr -d '\\\\' | head -60" % obj, timeout=20)
    print()
    print(out)
    print()

# Also: GL RPC module method enumeration (the gl-mesh JSON-RPC surface is where WPS likely lives)
print("######## GL RPC mesh methods (authoritative, from the SDK) ########")
rc, out, _ = b.run(
    "cat > /tmp/enum_mesh.py <<'PY'\n"
    "import gl_router as G, os\n", timeout=10)  # placeholder, we'll do it PC-side instead

b.close()

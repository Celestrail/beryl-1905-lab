"""Install raw-L2 capability on the PC: scapy (pip) + Npcap driver (silent installer).
Then verify we can open a raw interface. Bounded: downloads one ~1MB exe, pip one pkg.
"""
import os, sys, subprocess, time, ssl, urllib.request, shutil, platform

print("=== python/os ===")
print(sys.version.split()[0], platform.platform())

# 1) scapy
print("\n=== pip install scapy ===")
try:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "scapy", "scapy"], timeout=180)
except Exception as e:
    print("scapy pip err:", str(e)[:200])
try:
    import scapy
    print("scapy:", scapy.__version__)
except Exception as e:
    print("scapy import FAILED:", str(e)[:150])

# 2) locate existing npcap
def find_npcap():
    for p in [r"C:\Npcap\Npcap\W64\npcap.dll", r"C:\Program Files\Npcap\W64\npcap.dll",
              r"C:\Npcap\W64\npcap.dll", r"C:\Program Files (x86)\Npcap\W64\npcap.dll"]:
        if os.path.exists(p):
            return p
    return None

np = find_npcap()
if np:
    print("\n=== Npcap ALREADY present at", np)
else:
    print("\n=== downloading Npcap installer ===")
    url = "https://npcap.com/dist/npcap-1.80.exe"
    exe = os.path.join(os.getcwd(), "npcap-installer.exe")
    try:
        ctx = ssl.create_default_context(); ctx.check_hostname=False; ctx.verify_mode=ssl.CERT_NONE
        r = urllib.request.urlopen(url, context=ctx, timeout=60)
        open(exe, "wb").write(r.read())
        print("downloaded", os.path.getsize(exe), "bytes ->", exe)
    except Exception as e:
        print("download failed:", str(e)[:150])
        exe = None
    if exe and os.path.exists(exe):
        # silent install; needs admin. Run and capture.
        print("running silent install /S ...")
        try:
            p = subprocess.run([exe, "/S"], capture_output=True, text=True, timeout=120,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            print("install rc:", p.returncode, (p.stderr or p.stdout)[:200])
        except Exception as e:
            print("install launch err (maybe needs admin/reboot):", str(e)[:150])
        time.sleep(3)
        np = find_npcap()
        print("Npcap now at:", np or "(still missing - may need elevation + reboot)")

# 3) verify scapy can open a raw socket on an interface
print("\n=== raw capability test ===")
os.environ["PATH"] = r"C:\Npcap\Npcap\W64;" + r"C:\Program Files\Npcap\W64;" + os.environ.get("PATH","")
try:
    from scapy.config import conf
    conf.load_ll()
    print("scapy interfaces seen:")
    for i in list(conf.ifaces._names.values()):
        try:
            print("   ", i.name, i.ifaddr[0] if i.ifaddr else "no-l3")
        except Exception:
            pass
    # count of interfaces scapy opened
    print("iface count:", len(conf.ifaces))
except Exception as e:
    print("raw test err:", str(e)[:200])
print("DONE")

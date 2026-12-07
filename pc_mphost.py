"""MpHost API attempt: start host AP NOKIA-PC01 / __WPA_KEY__ on the 8821CU.
MpHostCfg.dll: MpHostInitiate -> MpHostCreateInterface(host-cfg GUID) ->
SetConfiguration(null,null) -> MpHostCreateHostAP(ap GUID) -> SetProfile -> Start.
Prints each HRESULT; then verifies via netsh + vEthernet."""
import ctypes, subprocess, time
from ctypes import c_uint32, c_uint16, c_byte, c_void_p, c_long, POINTER, Structure

class GUID(Structure):
    _fields_ = [("d1", c_uint32), ("d2", c_uint16), ("d3", c_uint16), ("d4", c_byte * 8)]

def g(hi, d4):
    return GUID(int(hi, 16), 0x2d0f, 0x4d4d, bytes.fromhex(d4))
GUID_CFG = g("74dccbc9", "91622d614a9c64e2")   # MphHostConfig
GUID_AP  = g("74dccbb3", "91622d614a9c64e2")   # MphHostAP

class MphProfile(Structure):
    _fields_ = [
        ("Profile", GUID),
        ("wVersion", c_uint32),
        ("wType", c_uint32),
        ("wFlags", c_uint16),
        ("wInterfaceType", c_uint16),
        ("wSsid", c_uint16 * 33),
        ("wSsidSize", c_byte),
        ("wPass", c_uint16 * 65),
        ("wPassSize", c_uint32),
        ("dwReserved", c_uint32 * 15),
    ]

dll = ctypes.WinDLL("MpHostCfg.dll")
dll.MpHostInitiate.argtypes = []
dll.MpHostInitiate.restype = c_long
dll.MpHostCreateInterface.argtypes = [POINTER(GUID), POINTER(c_void_p)]
dll.MpHostCreateInterface.restype = c_long
dll.MpHostCreateHostAP.argtypes = [POINTER(GUID), POINTER(c_void_p)]
dll.MpHostCreateHostAP.restype = c_long

def call_vtbl(ptr, idx, *args):
    vt = ctypes.cast(ctypes.cast(ptr, POINTER(c_void_p)).contents, POINTER(POINTER(c_long)))
    f = vt.contents[idx]
    for a in args:
        f.argtypes = f.argtypes or None
    f.argtypes = [c_void_p] * (1 + len(args))
    f.restype = c_long
    return f(ptr, *[ctypes.cast(a, c_void_p) if isinstance(a, (MphProfile,)) else a for a in args])

def sh(line, timeout=60):
    r = subprocess.run(line, shell=True, capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout + r.stderr)

h = dll.MpHostInitiate()
print("MpHostInitiate -> 0x%08x" % h)
out = c_void_p()
h = dll.MpHostCreateInterface(ctypes.byref(GUID_CFG), ctypes.byref(out))
print("MpHostCreateInterface(cfg) -> 0x%08x" % h)
if h != 0:
    raise SystemExit("cannot get host-config iface: 0x%08x" % h)
vt = ctypes.cast(ctypes.cast(out, POINTER(c_void_p)).contents, POINTER(POINTER(c_long)))
setcfg = vt.contents[3]; sethost = vt.contents[4]
setcfg.argtypes = [c_void_p, c_void_p]; setcfg.restype = c_long
sethost.argtypes = [c_void_p]; sethost.restype = c_long

prof = MphProfile()
prof.Profile = GUID_AP   # profile type tag: the AP profile GUID
prof.wVersion = 3
prof.wType = 1          # WPA2-Personal
prof.wFlags = 3         # 2.4 + 5 GHz
prof.wInterfaceType = 1 # host AP
ssid = "NOKIA-PC01"; key = "__WPA_KEY__"
for i, ch in enumerate(ssid):
    prof.wSsid[i] = ord(ch)
prof.wSsidSize = len(ssid)
for i, ch in enumerate(key):
    prof.wPass[i] = ord(ch)
prof.wPassSize = len(key)

h1 = setcfg(None, ctypes.byref(prof)); print("SetConfiguration(profile) -> 0x%08x" % h1)
if h1 != 0:
    h1 = setcfg(None, None); print("SetConfiguration(null,null) -> 0x%08x" % h1)
h2 = sethost(None); print("SetHostInterface(null) -> 0x%08x" % h2)

out2 = c_void_p()
h = dll.MpHostCreateHostAP(ctypes.byref(GUID_AP), ctypes.byref(out2))
print("MpHostCreateHostAP -> 0x%08x" % h)
if h != 0:
    raise SystemExit("no host AP interface: 0x%08x" % h)
vt2 = ctypes.cast(ctypes.cast(out2, POINTER(c_void_p)).contents, POINTER(POINTER(c_long)))
sprof = vt2.contents[3]; start = vt2.contents[4]; stop = vt2.contents[5]
sprof.argtypes = [c_void_p]; sprof.restype = c_long
start.argtypes = [c_void_p]; start.restype = c_long
h3 = sprof(out2, ctypes.byref(prof)); print("SetProfile -> 0x%08x" % h3)
h4 = start(out2); print("Start -> 0x%08x" % h4)

time.sleep(8)
rc, o = sh("netsh wlan show hostednetwork")
print(o[:400])
rc, o = sh("powershell -NoProfile -Command \"Get-NetAdapter | Where-Object {$_.Name -like 'vEthernet*'} | Select-Object Name,Status | Format-Table -AutoSize\"")
print(o)
rc, o = sh("powershell -NoProfile -Command \"(Get-NetIPAddress | Where-Object {$_.IPAddress -like '192.168.137.*'}) | ForEach-Object { $_.InterfaceAlias + ' ' + $_.IPAddress }\"")
print("137.x IPs:", o.strip() or "none")
print("DONE", "AP STARTED" if h4 == 0 else "AP FAILED")


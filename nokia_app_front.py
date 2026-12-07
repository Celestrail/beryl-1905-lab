import subprocess, time, os, re
DEV = "192.168.8.181:5555"
def adb(*a, to=40, inp=None):
    r = subprocess.run(["adb"] + list(a), capture_output=True, text=True, timeout=to, input=inp)
    return (r.stdout + r.stderr).strip()
def sh(cmd, to=40):
    return adb("-s", DEV, "shell", cmd, to=to)

print("== real launcher activity ==")
print(sh("cmd package resolve-activity --brief com.nokia.wifi 2>/dev/null | grep -i nokia | tail -1"))
print("nokia app running pid:", sh("ps -A | grep com.nokia.wifi") or "(not running)")

print("\n== launch via monkey (clear log first) ==")
sh("logcat -c", to=10)
print(sh("monkey -p com.nokia.wifi -c android.intent.category.LAUNCHER 1 2>&1 | tail -3", to=25))
time.sleep(16)
print("focus now:", sh("dumpsys window 2>/dev/null | grep mCurrentFocus | tail -1", to=25))
print("nokia pid:", sh("ps -A | grep com.nokia.wifi") or "(still not running)")

print("\n== nokia app logcat (onboard/zerotouch/gateway/195/beacon) ==")
pid = sh("ps -A | grep com.nokia.wifi | awk '{print $2}' | head -1").strip()
if pid:
    out = sh("logcat -d --pid=%s 2>/dev/null | grep -aiE 'nokia|zerotouch|zero_touch|onboard|gateway|gwif|beacon|e0:1f|ac:8f|mdns|nokiadevice|http|403|192.168'" % pid, to=35)
    print(out[:3000] or "(no app-specific log lines)")
else:
    print("(nokia pid not found - trying global logcat)")
    print(sh("logcat -d -t 800 | grep -aiE 'nokia|com.nokia.wifi' | tail -40", to=35)[:2500])

print("\n== screencap the app ==")
sh("screencap -p /sdcard/nk2.png", to=20)
print(adb("-s", DEV, "pull", "/sdcard/nk2.png", os.path.join(os.getcwd(), "nokia2_state.png"), to=30)[:120])

print("\n== UI hierarchy of the nokia app (clickable + text) ==")
sh("uiautomator dump /sdcard/uix.xml 2>/dev/null | tail -1", to=25)
xml = sh("cat /sdcard/uix.xml", to=20)
for n in re.findall(r"<node[^>]*>", xml):
    txt = re.search(r'text="([^"]*)"', n); rid = re.search(r'resource-id="([^"]*)"', n)
    cls = re.search(r'class="([^"]*)"', n); cl = 'clickable="true"' in n
    t = (txt.group(1) if txt else ""); r = (rid.group(1) if rid else ""); c = (cls.group(1).split(".")[-1] if cls else "")
    if "nokia" in r.lower() or t:
        print("  %-10s rid=%-50s click=%s text=%s" % (c, r[:50], "Y" if cl else ".", t[:50]))
print("DONE-APP")

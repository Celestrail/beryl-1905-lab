import subprocess, time, os, re
DEV = "192.168.8.181:5555"
def adb(*a, to=40):
    r = subprocess.run(["adb"] + list(a), capture_output=True, text=True, timeout=to)
    return (r.stdout + r.stderr).strip()
def sh(cmd, to=40):
    return adb("-s", DEV, "shell", cmd, to=to)
def tap(rid, label=""):
    print("tap:", label or rid)
    print(sh("uiautomator dump /sdcard/u.xml 2>/dev/null | tail -1", to=25))
    xml = sh("cat /sdcard/u.xml", to=20)
    m = re.search(r'<node[^>]*resource-id="%s"[^>]*>' % re.escape(rid), xml)
    if not m:
        print("  rid not found in dump:", rid); return False
    b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', m.group(0))
    if not b:
        print("  no bounds for", rid); return False
    x = (int(b.group(1)) + int(b.group(3))) // 2
    y = (int(b.group(2)) + int(b.group(4))) // 2
    print("  -> tap (%d,%d)" % (x, y))
    print(sh("input tap %d %d" % (x, y), to=10))
    return True

def ui(label):
    sh("uiautomator dump /sdcard/u.xml 2>/dev/null | tail -1", to=25)
    xml = sh("cat /sdcard/u.xml", to=20)
    print("== %s ==" % label)
    for n in re.findall(r"<node[^>]*>", xml):
        txt = re.search(r'text="([^"]*)"', n); rid = re.search(r'resource-id="([^"]*)"', n)
        cls = re.search(r'class="([^"]*)"', n); cl = 'clickable="true"' in n
        t = (txt.group(1) if txt else ""); r = (rid.group(1) if rid else ""); c = (cls.group(1).split(".")[-1] if cls else "")
        if t or r:
            print("  %-12s rid=%-42s click=%s text=%s" % (c, r[:42], "Y" if cl else ".", t[:60]))

# 1) dismiss root dialog
tap("android:id/button2", "Okay (root dialog)")
time.sleep(3)
sh("screencap -p /sdcard/nk3.png", to=20); adb("-s", DEV, "pull", "/sdcard/nk3.png", os.path.join(os.getcwd(), "nokia3_rootdlg.png"), to=30)
ui("after Okay")

# if another dialog still up, tap its positive button again
for i in range(3):
    xml = sh("cat /sdcard/u.xml", to=15)
    if "alertTitle" in xml or "button2" in xml and "Device State" in xml:
        tap("android:id/button2", "dismiss dialog #%d" % i)
        time.sleep(2)
    else:
        break
sh("uiautomator dump /sdcard/u.xml 2>/dev/null", to=25)
ui("main screen")
print("DONE-DIALOGS")

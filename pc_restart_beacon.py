import subprocess, sys, os, time, urllib.request
# kill existing pc_l1_beacon procs first (avoid two servers fighting over :80)
subprocess.run(["powershell", "-NoProfile", "-Command",
                "Get-CimInstance Win32_Process -Filter \"name='python.exe'\" | "
                "Where-Object { $_.CommandLine -match 'pc_l1_beacon' } | "
                "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"],
               capture_output=True, timeout=30)
time.sleep(2)
p = subprocess.Popen([sys.executable, "pc_l1_beacon.py"], cwd=os.getcwd(),
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
time.sleep(8)
print("beacon pid", p.pid, "alive:", p.poll() is None)
try:
    r = urllib.request.urlopen("http://127.0.0.1/whw_wlcountrycode_status_app.cgi?gmode=getcfgwlcc", timeout=35)
    print("country (via proxy to 193):", r.read().decode()[:200])
except Exception as e:
    print("country ERR:", str(e)[:140])
try:
    r = urllib.request.urlopen("http://127.0.0.1/get_devmap_cap_status_app.cgi", timeout=10)
    c = r.read().decode()
    print("caps local Cloudless:1 =", '"Cloudless_Support": 1' in c, "| Cloudless:0 =", '"Cloudless_Support": 0' in c)
except Exception as e:
    print("caps ERR:", str(e)[:140])
try:
    r = urllib.request.urlopen("http://127.0.0.1/login_app.cgi?chk", timeout=10)
    print("chk local identity:", r.read().decode()[:120])
except Exception as e:
    print("chk ERR:", str(e)[:140])

"""Full capability dump from Beacon 2 (193) + wider port scan of 195."""
import ssl, socket, json, http.client, sys, concurrent.futures

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

def get(ip, port, path, timeout=7):
    try:
        c = http.client.HTTPSConnection(ip, port, timeout=timeout, context=ctx) \
            if port in (443, 8443, 8099) else http.client.HTTPConnection(ip, port, timeout=timeout)
        c.request("GET", path, headers={"User-Agent": "Mozilla/5.0"})
        r = c.getresponse()
        b = r.read(400000).decode("utf-8", errors="replace")
        c.close()
        return r.status, b
    except Exception as e:
        return None, str(e)[:80]

print("########## 192.168.8.193 : main_web_app.cgi full ##########")
st, body = get("192.168.8.193", 443, "/main_web_app.cgi")
print("status:", st, "len:", len(body))
try:
    d = json.loads(body)
    print(json.dumps(d, indent=1)[:6000])
except Exception:
    print(body[:3000])

print("\n########## 193 : other unauthenticated endpoints ##########")
for p in ["/device_status_web_app.cgi?getroot", "/dashboard_device_status_web_app.cgi",
          "/wlan_config_status_web_app.cgi", "/lan_config_status_web_app.cgi",
          "/fw_version_web_app.cgi", "/version_web_app.cgi", "/upgrade_web_app.cgi"]:
    st, body = get("192.168.8.193", 443, p)
    print("  %-45s %s | %s" % (p, st, " ".join(body.split())[:200]))

print("\n########## 192.168.8.195 : wider port scan ##########")
PORTS = [80, 443, 8080, 8099, 8443, 8883, 7547, 3000, 5000, 8081, 8088, 9000,
         10000, 22, 23, 21, 53, 1900, 32400, 444, 8000, 8123, 9090, 5001, 5357]
def chk(p):
    s = socket.socket(); s.settimeout(1.0)
    try:
        s.connect(("192.168.8.195", p)); return p, True
    except Exception:
        return p, False
    finally:
        s.close()
with concurrent.futures.ThreadPoolExecutor(max_workers=25) as ex:
    found = [p for p, ok in ex.map(chk, PORTS) if ok]
print("open ports on 195:", found or "none")
print("ping 195:", end=" ")
import subprocess
print("alive" if "TTL=" in subprocess.run(["ping","-n","2","-w","1500","192.168.8.195"],
      capture_output=True, text=True).stdout else "no response")

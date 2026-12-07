"""Find 195's factory-reset / reboot CGI + payload from the LOCAL bundle (safe).
No network, no mutations - just locate the exact call so the next step fires
exactly one clean reset instead of blind POST probing."""
import re, glob, os

js = ""
for f in glob.glob("_195*.js*") + glob.glob("*195*.js*"):
    if os.path.isfile(f):
        js += open(f, encoding="utf-8", errors="replace").read()
print("bundle bytes:", len(js))

print("\n== reset / factory / reboot CGI endpoints ==")
for pat in ("factory_reset", "factoryReset", "FactoryReset", "factoryreset",
           "device_reset", "reset_device", "system_reset", "reboot",
           "device_action", "whw_device", "whw_reboot", "whw_system"):
    for m in re.finditer(re.escape(pat), js):
        h = m.start()
        seg = js[max(0, h-45):h+90].replace("\n", " ").replace("\r", "")
        print("  %-16s @%d: ...%s..." % (pat, h, seg))
        break  # one hit each is enough

print("\n== eX enum: action/verb names that mention reset/reboot ==")
for m in re.finditer(r'(\w{2,24})\s*=\s*"[^"]*(?:reset|reboot|Restore|restore)[^"]*"', js, re.I):
    print("  ", m.group()[:120])

print("\n== GET/POST method binding near 'reset' ==")
for m in re.finditer(r'.{0,60}reset.{0,80}', js, re.I):
    s = m.group().replace("\n", " ")
    if re.search(r'cgi|whw|act=|POST|GET|getRequestModel|method', s, re.I):
        print("  ...%s..." % s[:160])
        if len([1]) : pass

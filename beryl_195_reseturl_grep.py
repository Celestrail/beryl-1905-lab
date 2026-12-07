"""LOCAL bundle grep (no network): nail 195's exact standard factory-reset CGI +
any WSC/PBC 'start onboarding' trigger. This is the last 195 lever before the
firmware (B) decision."""
import re, glob, os

js = ""
for f in glob.glob("_195*.js*") + glob.glob("*195*.js*"):
    if os.path.isfile(f):
        js += open(f, encoding="utf-8", errors="replace").read()
print("bundle bytes:", len(js))

# 1) The relative-URL map: verb -> "cgi?query". Find the block that maps many verbs.
print("\n== relative-URL map block (verb:\"cgi?x\") ==")
# find the object literal that contains do_deep_factory_reset and neighbors
for m in re.finditer(r'do_deep_factory_reset:"([^"]+)"', js):
    h = m.start()
    # print a wide window around it to capture sibling verb->url mappings
    print("  ...%s..." % js[max(0,h-600):h+120].replace("\n"," ").replace("\r",""))
    break

print("\n== every verb->url mapping that mentions restore/reset/reboot/onboard/wsc/pbc ==")
for m in re.finditer(r'"([a-z_]{3,30})":"([a-z_]+(?:\.cgi|\?\w+)*)"', js):
    verb, url = m.group(1), m.group(2)
    if re.search(r'restore|reset|reboot|onboard|wsc|pbc|join|factory', verb + url, re.I):
        print("  %-28s -> %s" % (verb, url))

print("\n== do_factory_default specifically ==")
for m in re.finditer(r'do_factory_default["\']?\s*[:=]\s*["\'][^"\']*["\']', js):
    print("  ", m.group())

print("\n== WSC / push-button / zerotouch 'start' verbs ==")
for pat in ("push_button", "pushButton", "wps_start", "wps_start", "zerotouch.*start",
            "startOnboard", "StartOnboard", "wsc", "WSC", "pbc", "PBC", "join_be", "joinBe"):
    for m in re.finditer(pat, js):
        h = m.start()
        print("  %s @%d: ...%s..." % (pat, h, js[max(0,h-30):h+70].replace("\n"," ").replace("\r","")))
        break

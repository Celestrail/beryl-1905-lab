"""READ-ONLY: find the mother's StarHub box in AdGuard's client registry + confirm
filtering/blocklist state, so 'full exemption' targets the right client."""
import os, sys, base64
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def q(cmd, label, timeout=45):
    rc, out, err = b.run(cmd, timeout=timeout)
    print("\n=== [%s] %s ===" % ("OK" if rc==0 else "rc=%s"%rc, label))
    print(out if out.strip() else "(empty)")

# AGH runs with --glinet; control API on :3000. Try no-auth; capture HTTP status too.
api = "curl -s -m 6 -w ' [http=%{http_code}]' "
print("## 1) AdGuard self-info: filtering on? blocklist? mode?")
q(api+"http://127.0.0.1:3000/control/api/info", "AGH /info", 30)
print("\n## 2) AGH status (dns port, ip, running, safesearch) - shows how clients reach it")
q(api+"http://127.0.0.1:3000/control/api/status", "AGH /status", 30)
print("\n## 3) AGH clients list (auto-learned) - is 172.17.5.68 / .4 a registered client?")
q(api+"http://127.0.0.1:3000/control/api/clients", "AGH /clients", 30)
print("\n## 4) AGH per-client config (which clients have adblocking/parental off already?)")
q(api+"http://127.0.0.1:3000/control/api/clients/config", "AGH /clients/config", 30)
print("\n## 5) AGH global config (filtering_enabled, blocklist, safesearch_defaults, cache) - the full dns block of config.yaml")
q("sed -n '/^dns:/,/^[a-z]/p' /etc/AdGuardHome/config.yaml 2>/dev/null | head -60", "AGH config.yaml dns block")
print("\n## 6) is 172.17.5.0/24 a Tailscale subnet-router reach? (tailscale netcheck + routes)")
q("timeout 8 curl -s http://100.64.0.2:3000 2>/dev/null >/dev/null; tailscale status 2>/dev/null | head -30 || echo '(tailscale cli not on box / not authed)'; echo '--- tailscale UCI extra ---'; uci show tailscale 2>/dev/null | grep -iE 'subnet|route|ad|advertise' | head", "tailscale subnet-routes")

b.close()
print("\nDONE (read-only AGH client recon)")

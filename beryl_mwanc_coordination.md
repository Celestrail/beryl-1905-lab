# Beryl multi-WAN coordination note (session 326886f5, read-only)

Scope: **kmwan / netifyd / network-quality layer only.** I will NOT touch
gl-mesh / prplmesh / firmware / Beacon 193-195 onboarding — that's the other
session's domain (`5ccb4fe9`). All Beryl access this session was READ-ONLY via
their `beryl_ssh.py` (root@192.168.8.1). No UCI writes, no config edits, no
mesh commands.

## What I read (live, 2026-12-07 ~08:15)
- Box: GL-MT3000, OpenWrt 25.12.6, kernel 6.12.112 aarch64 (mediatek/filogic).
- Balancer ON: `kmwan` (mode=balance, level=custom, sensitivity=500, all
  members disabled=0) + `netifyd` running (`-R --thread-detection-cores=2`,
  autoconfig=1) + `network-quality` speedtests enabled.
- Default route is a kernel **multipath** with two nexthops:
  `eth0` (116.87.201.156, wired ISP) + `sta1` (10.239.12.43).
- `sta1` = Beryl's own WiFi **client** joined to the "Redmi Note 13 Pro 5G"
  hotspot (mobile plan) = the 2nd uplink.

## Findings (the "already done better?" answer is NO)
1. **The mobile hotspot leg (sta1) is NOT a kmwan member.** kmwan members are
   `wan`/`wwan`/`tethering` (ifaces eth0/wwan/tethering). No `wwan` class
   exists (no cellular modem) and no `tethering` iface — so the 2nd leg is a
   **raw static ECMP route**, not tracked/weighted/health-failover'd by the
   balancer. The thing that's supposed to give 1+1=2 is sitting *outside* the
   balancer.
2. **ECMP is mis-selecting.** `ip route get 1.1.1.1 from 116.87.201.156`
   (eth0's own source) → `dev sta1`; from sta1's source → `dev sta1`. Both
   collapse to sta1, so as configured the two legs are NOT distributing.
   (Two coexisting default records — the multipath one and a metric-1/2
   eth0/sta1 pair — are likely fighting.) Needs a live load test to confirm.
3. **Mobile leg may not be passing internet right now**: a 1-packet
   `ping -I sta1 1.1.1.1` got no reply (eth0 pinged fine). Inconclusive.

## If I build the kmwan integration (needs box-time, coordinated)
- Register the mobile hotspot iface (sta1 / 10.239.12) as a tracked kmwan
  member so netifyd's measured-speed weighting + failover cover it.
- Unify the two default-route records so wired+mobile distribute (not collapse).
- Confirm the mobile leg actually carries internet before claiming a sum.

## MESH-UI work added (session 326886f5, ~10:20): serving the island's mesh page into /www
  - COPY ONLY (no engine, no gl-mesh/prplmesh UCI, no apply.sh): /opt/mtkmesh/island/www/views/
    gl-sdk4-ui-mesh.common.js.gz -> /www/views/  +  7x i18n/gl-sdk4-ui-mesh.*.json -> /www/i18n/.
  - /www is overlayfs-persistent; rollback = delete the 8 copied files (baseline snapshot kept in
    /tmp/beryl-meshbridge-baseline.txt on the box).
  - MESH SESSION: don't wipe /overlay or reflash during this window; engine daemons stay theirs.

Do not act on this without clearing the box from the other session first.
## ⚠ ACTIVE WORK — session 326886f5 (kmwan/netifyd/multi-WAN layer), 2026-12-07 ~08:40
User authorised applying: A (remove the redundant default-route pair, keep the ECMP
multipath as sole owner), B (TCP health-check for the Redmi repeater uplink),
C (route policy: P2P/seeding forced via the wired leg only) on Beryl 192.168.8.1.
MESH SESSION: during this window (~30 min) do NOT: reload /etc/config/network or
wireless, flash/upgrade the box, reboot it, toggle the Redmi repeater uplink, or
write gl-mesh/prplmesh. Read-only inspection stays safe.
All writes go through SSH one at a time. Rollback for A:
  ip route add default via 116.87.200.1 dev eth0 src 116.87.201.156 metric 1
  ip route add default via 10.239.12.58 dev sta1 src 10.239.12.43 metric 2
On completion: banner removed from this file.

## C-scope update (session 326886f5, ~09:10): C is now a MARK-based "wired-only" policy:
  - firewall MARK 0x302 on: (a) StarHub box src 192.168.8.221 (all traffic),
    (b) P2P dest ports {45000 1337 4661 4665 51413 6689 6881 6883 8080 8088 8378 9094 10225} (source-agnostic).
  - procd service 'wired_only': routing table 64000 (default via LIVE eth0 gw, re-resolved/300s)
    + 'ip rule fwmark 0x302 lookup 64000' => marked traffic exits eth0 (StarHub fibre) only.
  - AdGuard: StarHub box client gets ad-blocking disabled (UI/persistent), so it runs unfiltered.
  - Unmarked traffic keeps netifyd ECMP (A). Rollback: remove service + 2 firewall rules + dhcp tag.
  MESH SESSION: C touches /etc/config/firewall, /etc/config/dhcp (tag only), + a new /etc/init.d/wired_only.
  Do NOT reload firewall/dhcp or reboot during this window.

## MTK-BerylControl-rip update (session 326886f5, ~10:55): user directed rip of the MTK 4.11.3 Beryl Control webroot onto Beryl (mesh woven through all UI pages).
Scope: PRESENTATION LAYER ONLY - /www swap + /usr/share/oui/menu.d/mesh.json + gl-ngx/websocket/mesh.lua + gl-validator.d/mesh.lua + nginx reload.
I will NOT touch gl-mesh/prplmesh daemons, /opt/mtkmesh, /opt/prplmesh, their UCI, or the boot chain. Backup of the current /www is at /overlay/www-op25-backup.tar.gz; rollback = re-extract + delete the 3 support files + nginx reload.
MESH SESSION: nginx reload briefly interrupts the web UI; do not flash/reboot during this window.

## MTK-rip COMPLETE (session 326886f5, ~11:35): work window CLOSED.
Applied: /www swapped to MTK 4.11.3 webroot (440-file tarball, md5-verified, from PC mtk4113_fs/www),
+ /usr/share/oui/menu.d/mesh.json + gl-ngx/websocket/mesh.lua + gl-validator.d/mesh.lua (validator = luac-5.4
bytecode, transferred BINARY-exact md5=d1dd5da9... ; first text-mode attempt corrupted it -> /rpc 500s, fixed + nginx restart).
RESULT: MTK Beryl Control live on :80, 'Mesh' item in left nav (Wireless->Mesh->Clients), #/mesh 'Mesh Nodes' panel renders,
/rpc 200 (auth-gate clean), all core pages load. GL op25 /www backed up at /overlay/www-op25-backup.tar.gz.
ROLLBACK (if user wants op25 back): rm -rf /www && tar xzf /overlay/www-op25-backup.tar.gz -C / && rm -f /usr/share/oui/menu.d/mesh.json /usr/share/gl-ngx/websocket/mesh.lua /usr/share/gl-validator.d/mesh.lua && /etc/init.d/nginx reload
MESH SESSION: I am DONE with the web layer; no further nginx/web writes planned. Engine/UCI/daemons untouched throughout.

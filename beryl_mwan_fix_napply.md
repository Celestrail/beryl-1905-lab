# Beryl multi-WAN fix — NO-APPLY diff (revised v2, read-only findings)
# Target: wired ISP (eth0) + phone mobile hotspot (sta1) spreading connections
# for generic multi-connection throughput. Nothing below is applied.
# The box is owned by the other (mesh) session until cleared.

## REVISED DIAGNOSIS (live, 2026-12-07 ~08:30)
- BOTH uplinks are UP and independent right now:
  - eth0 = 116.87.201.156/22 (wired ISP)  -> ping 0% loss, curl 204 in 0.010s
  - sta1 = 10.239.12.43/24 (phone hotspot) -> ping 100% loss BUT bytes flow,
    curl 204 in 0.071s. DIFFERENT subnets, DIFFERENT latency = two real pipes.
- The 100% ping loss on sta1 is **ICMP filtering by the mobile carrier, NOT a
  dead link**. (Cellular tethering routinely drops/deprioritizes ICMP.)
- Consequence: **any ICMP-ping health-check will falsely fail the mobile leg.**
  kmwan/netifyd must track sta1 with a **TCP-based check**, not ping.
- P2P/seeding on the mobile leg: user-confirmed blocked (carrier policy).
  For the "spread normal traffic" goal this is fine — just DON'T push torrent
  seeding through sta1. (Not independently confirmed; treat as user report.)

## ROUTE COLLISION (the actual thing stopping the sum)
/etc/config/network holds TWO competing default records:
   (a) default proto static
         nexthop via 116.87.200.1 dev eth0 weight 1   <- ECMP multipath
         nexthop via 10.239.12.58 dev sta1 weight 1
   (b) default via 116.87.200.1 dev eth0 ... metric 1  <- active/standby pair
       default via 10.239.12.58 dev sta1 ... metric 2
   They fight. (a) = per-connection SPREAD (what we want); (b) = failover
   (primary/backup). `ip route get` is collapsing onto sta1. Fix: keep ONE
   owner.

## PROPOSED CHANGES (review before applying, with the other session)
A. For generic multi-connection sum: keep the ECMP multipath default (a),
   remove the redundant metric-1/2 active/standby pair (b):
     - remove the standalone `default via ... metric 1` / `metric 2` routes
       that are NOT the kmwan-managed set
     - keep/recreate: default via {eth0,sta1} as one multipath record, weight 1
     - ensure kmwan/netifyd OWNS the default route (it is in balance mode)
   Verify spread:
     for i in $(seq 1 20); do ip route get 8.8.8.8 | grep -oE 'dev (eth0|sta1)'; done | sort | uniq -c
   Expect BOTH dev eth0 and dev sta1 to appear (new connections distributed).

B. Make the mobile leg a tracked, TCP-health-checked kmwan/netifyd member
   (so its measured-speed weighting + failover cover it, and its check is
   TCP not ICMP). THIS needs GL.iNet kmwan semantics the mesh session owns;
   I have not confirmed read-only how to add a sta1 (wifi-client) member.
   If it cannot be tracked, fall back to plain kernel ECMP (A only) and skip
   measured-weighting on the mobile leg.

C. Optional: don't steer P2P/torrent traffic through sta1 (carrier blocks it).
   A firewall rule redirecting seed traffic to eth0 only avoids dead seeds.

## WHAT I CAN / CANNOT DO
- CAN: apply A (route cleanup -> ECMP spread) once the box is cleared.
- CANNOT confirm B (GL.iNet kmwan member + TCP health-check for a wifi-hotspot
  leg) without GL.iNet kmwan semantics / the mesh session's box access.
- The sum is achievable for NORMAL multi-connection traffic now; p2p seeding
  stays on the wired leg only.

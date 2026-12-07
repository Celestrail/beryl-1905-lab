# beryl-1905-lab

Reverse-engineering & maintenance suite for a home Wi-Fi mesh: GL.iNet Beryl
AX (GL-MT3000) EasyMesh / 1905.1 / BSSP controller work, a Nokia Beacon 2
reference node, and a PC-spoofed L1 gateway that captures vendor web-app
traffic. All experiments ran against the author's own lab (192.168.8.x).

Only own code is included. No vendor binaries, no decompiled vendor code,
no vendor key material.

## Secrets
Every credential is stripped and replaced with a placeholder. Set env vars
before running anything:

  GLPW=...              Beryl SSH root password        (__GLPW__)
  NOKIA_UI_PASS=...     193 web UI admin password     (__NOKIA_UI_PASS__)
  WPA_KEY=...           PC hotspot WPA2 key           (__WPA_KEY__)
  DECO_ACCOUNT=...      Deco cloud account            (__DECO_ACCOUNT__)

beryl_ssh.py already reads GLPW from the environment.

## Layout
  *.py / *.sh / *.lua   experiment + maintenance scripts
  tools/                PC-side helpers (scrcpy/DeX relay, samba, pools)

## Privacy notes (public copy)
- Credentials: stripped to placeholders (__GLPW__, __NOKIA_UI_PASS__, __WPA_KEY__, __DECO_ACCOUNT__).
- Device MAC addresses: masked deterministically as MAC_01..MAC_45 (originals are your own
  hardware - Beryl, Nokia Beacon 2, Deco/HB710, PC NICs, phone).
- Lab IPs: kept as-is (private 192.168.x, non-routable; the lab layout is part of the
  documentation value of this repo).

"""Minimal paramiko SSH helper for the Beryl AX (root login, OpenWrt 21.02 base)."""
import os
import sys
import paramiko

HOST = "192.168.8.1"
USER = "root"
PORT = 22

_PW = os.environ.get("GLPW", "__GLPW__")


class BerylSSH:
    def __init__(self, host=HOST, user=USER, password=None, port=PORT):
        self.host = host
        self.user = user
        self.password = password or _PW
        self.port = port
        self.client = None

    def connect(self, timeout=15):
        if self.client:
            try:
                self.client.get_transport().send_ignore()
                return
            except Exception:
                self.client = None
        self.client = paramiko.SSHClient()
        self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        self.client.connect(self.host, username=self.user, password=self.password,
                            port=self.port, timeout=timeout,
                            allow_agent=False, look_for_keys=False)
        return self.client

    def run(self, cmd, timeout=40):
        self.connect()
        stdin, stdout, stderr = self.client.exec_command(cmd, timeout=timeout)
        out = stdout.read().decode(errors="replace")
        err = stderr.read().decode(errors="replace")
        rc = stdout.channel.recv_exit_status()
        return rc, out, err

    def close(self):
        if self.client:
            self.client.close()
            self.client = None


if __name__ == "__main__":
    b = BerylSSH()
    rc, out, err = b.run("echo SSH_OK && uname -a && cat /etc/openwrt_release 2>/dev/null | head -5")
    print("rc:", rc)
    print("out:", out)
    if err.strip():
        print("err:", err[:500])
    b.close()


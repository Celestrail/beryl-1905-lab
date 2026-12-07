"""Dump the Beacon 2 login crypto region."""
import re
js = open("beacon2_main.js", encoding="utf-8").read()
print("======== 276800 - 280200 ========")
print(js[276800:280200])

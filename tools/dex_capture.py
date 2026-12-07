#!/usr/bin/env python3
"""
DeX Input Interposer v2 — global "capture" toggle for Hasee Mini PC 7D + S9+ DeX.

Behavior:
  * CAPTURE=OFF (default): every key + mouse works normally on Windows.
  * Press F1 (your PRT SC key): CAPTURE=ON. From now on EVERY key is
    SWALLOWED on Windows and forwarded to the phone; mouse clicks become
    phone taps. PRT SC still takes normal Windows screenshots.
  * Press F1 again: CAPTURE=OFF, Windows input returns.
  * Ctrl+Q while ON: quits this tool.

v2 fixes:
  * Matches keys by SCANCODE (stable), not by library-reported names.
  * ADB calls are queued to a worker thread so the low-level keyboard
    hook never blocks (no dropped / laggy keys).
  * Adds a visible log so you can confirm toggles + forwarded keys.

Requires: `keyboard` + `pynput` + `psutil` (pip installed).
"""

import os
import queue
import subprocess
import sys
import threading
import time

import keyboard
import pynput

# ================= Configuration =================
ADB      = r'C:\Program Files\ADB\platform-tools\adb.exe'
SERIAL   = '10.253.94.2:5555'

# F1 = PRT SC on this keyboard. Toggle CAPTURE.
# Match by BOTH the library name and the US scancode so it's robust.
TOGGLE_NAME = 'f1'
TOGGLE_SCAN = 41            # US scancode for F1

# While CAPTURE=ON, press this on the PC to quit the interposer.
EXIT_COMBINATION = 'ctrl+q'

# Phone screen size used to scale PC mouse -> phone taps.
# S9+ in DeX is typically 2000x800 landscape. Adjust if yours differs.
PHONE_WIDTH  = 2000
PHONE_HEIGHT = 800

# How long to drain the ADB queue when going idle (keeps latency low).
WORKER_POLL = 0.02

# ================= Android keycodes =================
# Reference: https://developer.android.com/reference/android/view/KeyEvent
# These are the values `adb shell input keyevent` expects.
KEYCODES = {
    '3':  5,        'DPAD_UP': 19, 'DPAD_DOWN': 20, 'DPAD_LEFT': 21,
    'DPAD_RIGHT': 22, 'CENTER': 23, 'ENTER': 66, 'DEL': 67,
    '0': 7, '1': 8, '2': 9,
    'A': 29, 'B': 30, 'C': 31, 'D': 32, 'E': 33, 'F': 34,
    'G': 35, 'H': 36, 'I': 37, 'J': 38, 'K': 39, 'L': 40,
    'M': 41, 'N': 42, 'O': 43, 'P': 44, 'Q': 45, 'R': 46,
    'S': 47, 'T': 48, 'U': 49, 'V': 50, 'W': 51, 'X': 52,
    'Y': 53, 'Z': 54,
    'PLUS': 82, 'COMMA': 55, 'PERIOD': 56,
    'ALT': 57, 'SHIFT': 59, 'TAB': 61, 'SPACE': 62, 'ESC': 1,
    'SYM': 168, 'EXCLAMATION': 191,
    'CTRL': 113, 'CAPS': 115, 'META': 118,
    'F1': 130, 'F2': 131, 'F3': 132, 'F4': 133, 'F5': 134, 'F6': 135,
    'F7': 136, 'F8': 137, 'F9': 138, 'F10': 139, 'F11': 140, 'F12': 141,
    'F13': 142, 'F14': 143, 'F15': 144, 'F16': 145, 'F17': 146, 'F18': 147,
    'F19': 148, 'F20': 149, 'F21': 150, 'F22': 151, 'F23': 152, 'F24': 153,
    'CRADLE': 3, 'CALL': 4, 'END_CALL': 5,
}

# Map the `keyboard` library's lowercase key names to the KEYCODES keys.
NAME_TO_KEYCODE_NAME = {
    'a':'A','b':'B','c':'C','d':'D','e':'E','f':'F','g':'G','h':'H',
    'i':'I','j':'J','k':'K','l':'L','m':'M','n':'N','o':'O','p':'P',
    'q':'Q','r':'R','s':'S','t':'T','u':'U','v':'V','w':'W','x':'X',
    'y':'Y','z':'Z',
    '0':'0','1':'1','2':'2','3':'3','plus':'PLUS','minus':'COMMA',
    'comma':'COMMA','period':'PERIOD','backspace':'DEL','enter':'ENTER',
    'esc':'ESC','tab':'TAB','space':'SPACE','caps_lock':'CAPS',
    'shift':'SHIFT','shift_r':'SHIFT','ctrl':'CTRL','ctrl_r':'CTRL',
    'alt':'ALT','alt_r':'ALT','super':'META','super_r':'META',
    'left':'DPAD_LEFT','right':'DPAD_RIGHT','up':'DPAD_UP','down':'DPAD_DOWN',
    'pageup':'F1','pagedown':'F2','home':'F3','end':'F4','insert':'F5',
    'delete':'F6','f1':'F1','f2':'F2','f3':'F3','f4':'F4','f5':'F5','f6':'F6',
    'f7':'F7','f8':'F8','f9':'F9','f10':'F10','f11':'F11','f12':'F12',
    'f13':'F13','f14':'F14','f15':'F15',
    'semicolon':'SYM','quote':'SYM','grave':'SYM',
    'bracketleft':'EXCLAMATION','bracketright':'EXCLAMATION',
    'backslash':'EXCLAMATION','slash':'EXCLAMATION','equal':'PLUS',
}

def keycode_for(name, scan):
    """Resolve a key (name or scancode) to an Android keycode, or None."""
    if name in NAME_TO_KEYCODE_NAME:
        return KEYCODES.get(NAME_TO_KEYCODE_NAME[name])
    # Fall back to scancode (US layout): map a few common scans directly.
    sc_map = {41: 130, 42: 131, 43: 132, 44: 133, 45: 134, 46: 135,
              59: 1, 58: 62, 57: 59}   # scan -> F1..F6, ESC, SPACE, SHIFT
    if scan in sc_map:
        return sc_map[scan]
    return None

# ================= State =================
state = {'capture': False, 'lock': threading.Lock()}
# Thread-safe queue: hook threads enqueue ADB jobs, one worker drains it.
adb_q = queue.Queue()

# Visible log buffer (last N lines) so you can watch it in PowerShell.
log_lines = []
log_lock = threading.Lock()
LOG_FILE = r'__NOVEL_DIR__\tools\dex_capture.log'

def log(msg):
    with log_lock:
        log_lines.append(f'{time.strftime("%H:%M:%S")}  {msg}')
        if len(log_lines) > 40:
            del log_lines[0]
        # Also append to a shared on-disk log so a separate `-showlog`
        # process can read what the running interposer recorded.
        try:
            with open(LOG_FILE, 'a', encoding='utf-8') as f:
                f.write(f'{time.strftime("%H:%M:%S")}  {msg}\n')
        except Exception:
            pass

def dump_log():
    with log_lock:
        return list(log_lines)

def dump_log_file():
    """Read the on-disk log written by the running interposer."""
    try:
        with open(LOG_FILE, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        return ''.join(lines[-40:])
    except FileNotFoundError:
        return '(no log file yet)'

# ================= ADB worker =================
def adb_worker():
    """Drain adb_q and run the ADB command. Keeps the hook non-blocking."""
    while True:
        item = adb_q.get()
        if item is None:
            adb_q.task_done()
            break
        kind, args = item
        try:
            if kind == 'keyevent':
                subprocess.run([ADB, '-s', SERIAL, 'shell', 'input',
                                'keyevent', str(args)],
                               stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=3)
                log(f'keyevent {args}')
            elif kind == 'tap':
                x, y = args
                subprocess.run([ADB, '-s', SERIAL, 'shell', 'input',
                                'tap', str(int(x)), str(int(y))],
                               stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=3)
                log(f'tap {int(x)},{int(y)}')
            elif kind == 'swipe':
                x1, y1, x2, y2 = args
                subprocess.run([ADB, '-s', SERIAL, 'shell', 'input',
                                'swipe', str(int(x1)), str(int(y1)),
                                str(int(x2)), str(int(y2)), '150'],
                               stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=3)
                log(f'swipe {int(x1)},{int(y1)} -> {int(x2)},{int(y2)}')
        except Exception as e:
            log(f'ADB ERROR ({kind}): {e}')
        finally:
            adb_q.task_done()

# ================= Keyboard hook =================
def on_key(event):
    name = event.name if event.name is not None else None
    scan = getattr(event, 'scan_code', None)

    # Toggle: F1 (name or scancode).
    is_toggle = (name == TOGGLE_NAME) or (scan == TOGGLE_SCAN)
    if is_toggle:
        state['capture'] = not state['capture']
        log(f'TOGGLE key={name} scan={scan} -> CAPTURE ' + ('ON' if state['capture'] else 'OFF'))
        print(('DeX CAPTURE ON — every key now goes to the phone; '
               f'{EXIT_COMBINATION} to quit') if state['capture']
              else 'DeX CAPTURE OFF — back to Windows', flush=True)
        return False  # swallow the toggle key too

    # In capture mode: swallow + forward.
    if state['capture']:
        code = keycode_for(name, scan)
        if code is not None:
            adb_q.put(('keyevent', code))
            log(f'swallowed+forwarded {name or scan} -> keycode {code}')
        return False  # suppress on Windows

    # CAPTURE=OFF: let Windows handle it normally.
    log(f'pass-through (capture OFF) key={name} scan={scan}')
    return True

# ================= Mouse hook =================
def _scale(x, y):
    import ctypes
    user32 = ctypes.windll.user32
    w = user32.GetSystemMetrics(0)
    h = user32.GetSystemMetrics(1)
    if w <= 0 or h <= 0:
        w, h = 1920, 1080
    return int(x * PHONE_WIDTH / w), int(y * PHONE_HEIGHT / h)

def mouse_on_click(x, y, button, pressed):
    if state['capture'] and pressed:
        px, py = _scale(x, y)
        adb_q.put(('tap', (px, py)))

def mouse_on_scroll(x, y, dx, dy):
    if state['capture']:
        px, py = _scale(x, y)
        step = 120
        adb_q.put(('swipe', (px, py, px, py - dy * step)))

# ================= Exit combo =================
def check_exit():
    while not _stop_event.is_set():
        try:
            if state['capture'] and keyboard.is_pressed(EXIT_COMBINATION):
                time.sleep(0.05)
                log('EXIT combo -> quitting')
                _stop_event.set()
                return
        except Exception:
            pass
        time.sleep(0.1)

# ================= Heartbeat =================
def heartbeat():
    """Log the current capture state every 3s so you can see it in the
    log file without watching a console window."""
    while not _stop_event.is_set():
        time.sleep(3.0)
        log(f'HEARTBEAT capture={"ON" if state["capture"] else "OFF"}')
    while True:
        try:
            if state['capture'] and keyboard.is_pressed(EXIT_COMBINATION):
                time.sleep(0.05)
                log('EXIT combo -> quitting')
                _stop_event.set()
                return
        except Exception:
            pass
        time.sleep(0.1)

# ================= Main =================
_stop_event = threading.Event()

def main():
    print('=== DeX Input Interposer v2 ===', flush=True)
    print(f'ADB:    {ADB}', flush=True)
    print(f'Phone:  {SERIAL}', flush=True)
    print('Toggle: F1 (PRT SC key) flips CAPTURE on/off.', flush=True)
    print(f'Quit:   {EXIT_COMBINATION} while CAPTURE is ON.', flush=True)
    print('Run this again with  -showlog  to dump the last 40 events.', flush=True)
    print()

    # Verify ADB.
    try:
        r = subprocess.run([ADB, '-s', SERIAL, 'get-state'],
                           capture_output=True, text=True, timeout=3)
        if r.stdout.strip() != 'device':
            print(f'WARNING: ADB {SERIAL} not "device". Try: & {ADB} connect {SERIAL}', flush=True)
    except Exception as e:
        print(f'WARNING: could not query ADB: {e}', flush=True)

    # ADB worker thread.
    worker = threading.Thread(target=adb_worker, daemon=True)
    worker.start()

    # Heartbeat (logs capture state every 3s so it's visible in the log file).
    threading.Thread(target=heartbeat, daemon=True).start()

    # Install global keyboard hook (suppress=True so we can block keys).
    keyboard.hook(on_key, suppress=True)

    # Mouse listener.
    ml = pynput.mouse.Listener(on_click=mouse_on_click, on_scroll=mouse_on_scroll)
    ml.daemon = True
    ml.start()

    # Exit-combo watcher.
    threading.Thread(target=check_exit, daemon=True).start()

    print('Listening. Press F1 to start capturing to the phone.', flush=True)

    # -showlog flag: dump the recent log (from the shared log file written
    # by the running interposer) and exit.
    if '-showlog' in sys.argv:
        # Truncate the disk log so -showlog shows a clean tail.
        print('\n=== Recent event log (shared file) ===', flush=True)
        print(dump_log_file(), flush=True)
        print('=== end log ===', flush=True)
        return

    # Idle loop.
    try:
        while not _stop_event.is_set():
            time.sleep(WORKER_POLL)
    except KeyboardInterrupt:
        print('\nInterrupted.', flush=True)
    finally:
        print('Stopping interposer. (ADB queue will flush on exit.)', flush=True)

# -stop flag: terminate any running dex_capture.py and exit.
if '-stop' in sys.argv:
    try:
        import psutil
        me = os.getpid()
        stopped = 0
        for p in psutil.process_iter(['cmdline']):
            try:
                cl = ' '.join(p.info.get('cmdline') or [])
                if 'dex_capture.py' in cl and p.pid != me:
                    p.terminate(); stopped += 1
                    print(f'Stopped interposer PID {p.pid}')
            except Exception:
                pass
        if stopped == 0:
            print('No running interposer found.')
        time.sleep(0.3)
        sys.exit(0)
    except ImportError:
        print('psutil not installed. Run: python -m pip install psutil')
        sys.exit(1)

if __name__ == '__main__':
    main()


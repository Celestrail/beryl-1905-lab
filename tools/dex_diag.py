#!/usr/bin/env python3
"""
Diagnostic: run the interposer for 20s, log every on_key event with its
name + scan_code + state.capture, so we can see exactly what the hook
is receiving and whether state.capture is toggling.
"""
import os
import sys
import time
import threading

import keyboard
import pynput

ADB      = r'C:\Program Files\ADB\platform-tools\adb.exe'
SERIAL   = '10.253.94.2:5555'
TOGGLE_KEYS = {'f1', 'f13', 'f14', 'f15'}
TOGGLE_SCANS  = {41}

state = {'capture': False}

events = []
events_lock = threading.Lock()

def log(msg):
    with events_lock:
        events.append(f'{time.strftime("%H:%M:%S")}  {msg}')

def on_key(event):
    key = event.name if event.name is not None else str(event.scan_code)
    scan = event.scan_code if hasattr(event, 'scan_code') else None

    log(f'on_key key={key!r} scan={scan} capture={state["capture"]}')

    is_toggle = (key in TOGGLE_KEYS) or (scan is not None and scan in TOGGLE_SCANS)
    if is_toggle:
        state['capture'] = not state['capture']
        log(f'  -> toggle -> capture={state["capture"]}')
        return False

    if state['capture']:
        log(f'  -> swallow (would forward)')
        return False

    return True

def mouse_on_move(x, y):
    if state['capture']:
        log(f'mouse_move x={x:.0f} y={y:.0f}')

def mouse_on_click(x, y, button, pressed):
    if state['capture'] and pressed:
        log(f'mouse_click x={x:.0f} y={y:.0f} button={button}')

def main():
    print('Diagnostic interposer running. Press F1 a few times, type a few keys, click. It will auto-stop in 25s.', flush=True)

    keyboard.hook(on_key, suppress=True)

    ml = pynput.mouse.Listener(on_move=mouse_on_move, on_click=mouse_on_click)
    ml.daemon = True
    ml.start()

    time.sleep(25)

    print('\n=== EVENT LOG ===')
    with events_lock:
        for e in events:
            print(e)

if __name__ == '__main__':
    main()

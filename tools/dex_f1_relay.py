#!/usr/bin/env python3
"""F1 focus toggle for the visible scrcpy UHID relay.

scrcpy itself handles all phone keyboard and mouse input. This helper only
switches Windows focus; it does not intercept other keys or restart scrcpy.
"""

import ctypes
import ctypes.wintypes
import time

import keyboard


WINDOW_TITLE = "DeX-UHID-Relay"
user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.FindWindowW.argtypes = (ctypes.c_wchar_p, ctypes.c_wchar_p)
user32.FindWindowW.restype = ctypes.wintypes.HWND
user32.GetForegroundWindow.restype = ctypes.wintypes.HWND
user32.IsWindow.argtypes = (ctypes.wintypes.HWND,)
user32.IsWindow.restype = ctypes.wintypes.BOOL
user32.ShowWindow.argtypes = (ctypes.wintypes.HWND, ctypes.c_int)
user32.SetForegroundWindow.argtypes = (ctypes.wintypes.HWND,)
user32.SetForegroundWindow.restype = ctypes.wintypes.BOOL
user32.GetWindowThreadProcessId.argtypes = (ctypes.wintypes.HWND, ctypes.c_void_p)
user32.GetWindowThreadProcessId.restype = ctypes.wintypes.DWORD
user32.AttachThreadInput.argtypes = (ctypes.wintypes.DWORD, ctypes.wintypes.DWORD, ctypes.wintypes.BOOL)
user32.AttachThreadInput.restype = ctypes.wintypes.BOOL
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.GetCurrentThreadId.restype = ctypes.wintypes.DWORD

previous_window = None


def activate_window(hwnd):
    foreground = user32.GetForegroundWindow()
    current_thread = kernel32.GetCurrentThreadId()
    foreground_thread = user32.GetWindowThreadProcessId(foreground, None) if foreground else 0
    attached = bool(foreground_thread and foreground_thread != current_thread and
                    user32.AttachThreadInput(current_thread, foreground_thread, True))
    try:
        user32.ShowWindow(hwnd, 5)
        return bool(user32.SetForegroundWindow(hwnd))
    finally:
        if attached:
            user32.AttachThreadInput(current_thread, foreground_thread, False)


def toggle_focus():
    global previous_window
    scrcpy_window = user32.FindWindowW(None, WINDOW_TITLE)
    if not scrcpy_window:
        return
    foreground = user32.GetForegroundWindow()
    if foreground == scrcpy_window:
        if previous_window and user32.IsWindow(previous_window):
            activate_window(previous_window)
        return
    if foreground and user32.IsWindow(foreground):
        previous_window = foreground
    activate_window(scrcpy_window)


def main():
    keyboard.add_hotkey("f1", toggle_focus, suppress=True)
    while True:
        time.sleep(1)


if __name__ == "__main__":
    main()

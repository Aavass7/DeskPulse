"""
Native Windows API monitor using ctypes.
Consumes virtually 0 MB extra memory and zero heavy dependencies.
"""

import ctypes
from ctypes import wintypes
import os
import psutil

# Load User32 and Kernel32
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# Win32 Constants
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("dwTime", wintypes.DWORD),
    ]


def get_idle_duration_seconds() -> float:
    """
    Returns the number of seconds since the last user input (keyboard or mouse).
    Uses native GetLastInputInfo.
    """
    lii = LASTINPUTINFO()
    lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
    if user32.GetLastInputInfo(ctypes.byref(lii)):
        millis_since_boot = kernel32.GetTickCount()
        idle_millis = millis_since_boot - lii.dwTime
        return max(0.0, idle_millis / 1000.0)
    return 0.0


def get_foreground_window_info() -> dict:
    """
    Retrieves the foreground window's title, process executable name, and full path.
    """
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return {
            "hwnd": 0,
            "title": "Desktop / Idle",
            "app_name": "explorer.exe",
            "app_path": "",
            "pid": 0,
        }

    # 1. Get Window Title
    length = user32.GetWindowTextLengthW(hwnd)
    if length > 0:
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        title = buffer.value.strip()
    else:
        title = ""

    # 2. Get Process ID
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    process_id = pid.value

    app_name = "unknown"
    app_path = ""

    if process_id > 0:
        # Try native QueryFullProcessImageNameW first
        h_process = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, process_id)
        if not h_process:
            h_process = kernel32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, process_id)

        if h_process:
            try:
                buf_size = wintypes.DWORD(1024)
                exe_buf = ctypes.create_unicode_buffer(buf_size.value)
                if kernel32.QueryFullProcessImageNameW(h_process, 0, exe_buf, ctypes.byref(buf_size)):
                    app_path = exe_buf.value
                    app_name = os.path.basename(app_path)
            finally:
                kernel32.CloseHandle(h_process)

        # Fallback to psutil if query failed (e.g. some system processes)
        if not app_name or app_name == "unknown":
            try:
                proc = psutil.Process(process_id)
                app_name = proc.name()
                app_path = proc.exe()
            except Exception:
                pass

    if not title:
        title = app_name or "Active Window"

    return {
        "hwnd": hwnd,
        "title": title,
        "app_name": app_name.lower(),
        "app_path": app_path,
        "pid": process_id,
    }

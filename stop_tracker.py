"""
Stops any running DeskPulse background tracker process cleanly.
"""

import os
import psutil

current_pid = os.getpid()
stopped = False

for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
    try:
        if proc.pid == current_pid:
            continue
        cmdline = proc.info.get('cmdline') or []
        cmdline_str = " ".join(cmdline).lower()
        if "main.py" in cmdline_str or "deskpulse" in cmdline_str:
            print(f"[DeskPulse] Terminating background process (PID: {proc.pid})...")
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except psutil.TimeoutExpired:
                proc.kill()
            stopped = True
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        pass

if stopped:
    print("[DeskPulse] Background tracker stopped successfully.")
else:
    print("[DeskPulse] No running background tracker process found.")

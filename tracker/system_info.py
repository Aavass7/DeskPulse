"""
System identity detection for DeskPulse.
Automatically identifies the computer/device name and logged-in user without manual configuration.
"""

import os
import platform
import getpass


def get_computer_name() -> str:
    """
    Returns the sanitized hostname/computer name of the current machine.
    Uses environment COMPUTERNAME on Windows, falling back to platform.node().
    """
    name = os.environ.get("COMPUTERNAME") or platform.node() or "Unknown-PC"
    return name.strip()


def get_username() -> str:
    """
    Returns the current logged-in OS username.
    """
    try:
        user = os.environ.get("USERNAME") or getpass.getuser() or "Unknown-User"
    except Exception:
        user = os.environ.get("USERNAME") or "Unknown-User"
    return user.strip()


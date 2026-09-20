"""
Background Tracker Service.
Polls Win32 foreground window and user idle state, aggregates sessions, and persists to SQLite.
"""

import threading
import time
from datetime import datetime
from tracker.win32_monitor import get_foreground_window_info, get_idle_duration_seconds
from tracker.database import Database
from tracker.classifier import Classifier
from tracker.detail_parser import parse_activity_detail
from tracker.system_info import get_computer_name, get_username


class TrackerService:
    def __init__(self, db: Database, classifier: Classifier):
        self.db = db
        self.classifier = classifier
        self._stop_event = threading.Event()
        self._thread = None
        self.is_paused = False
        self.afk_timeout_seconds = float(self.db.get_setting("afk_timeout_seconds", "180"))
        self.computer_name = get_computer_name()
        self.user_name = get_username()

        # Current live state
        self.current_state = {
            "app_name": "Initializing...",
            "window_title": "",
            "detail_type": "window",
            "detail_name": "",
            "site_or_project": "",
            "category": "neutral",
            "is_afk": False,
            "idle_seconds": 0.0,
            "is_paused": False,
            "computer_name": self.computer_name,
            "user_name": self.user_name,
            "tracking_since": datetime.now().isoformat()
        }

    def start(self):
        """Starts background tracking thread."""
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, name="DeskPulseTracker", daemon=True)
        self._thread.start()

    def stop(self):
        """Signals tracking thread to stop."""
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    def pause(self):
        self.is_paused = True
        self.current_state["is_paused"] = True

    def resume(self):
        self.is_paused = False
        self.current_state["is_paused"] = False

    def toggle_pause(self):
        if self.is_paused:
            self.resume()
        else:
            self.pause()
        return self.is_paused

    def get_live_status(self):
        """Returns instantaneous snapshot of current activity."""
        state = dict(self.current_state)
        state["afk_timeout_seconds"] = self.afk_timeout_seconds
        return state

    def set_afk_timeout(self, seconds: float):
        self.afk_timeout_seconds = max(10.0, float(seconds))
        self.db.set_setting("afk_timeout_seconds", str(int(self.afk_timeout_seconds)))

    def _run_loop(self):
        tick_interval = 1.0  # Check once per second (virtually 0% CPU)

        while not self._stop_event.is_set():
            loop_start = time.time()

            if not self.is_paused:
                try:
                    idle_sec = get_idle_duration_seconds()
                    is_afk = idle_sec >= self.afk_timeout_seconds

                    if is_afk:
                        app_name = "idle / away"
                        app_path = ""
                        window_title = f"Away from computer ({int(idle_sec)}s inactive)"
                        category = "afk"
                        detail_type = "afk"
                        detail_name = "Away from computer"
                        site_or_project = "Idle"
                    else:
                        win_info = get_foreground_window_info()
                        app_name = win_info["app_name"]
                        app_path = win_info["app_path"]
                        window_title = win_info["title"]
                        category = self.classifier.classify(app_name, window_title)

                        # Parse granular detail (Excel file, Chrome tab, VS Code file, etc.)
                        parsed = parse_activity_detail(app_name, window_title)
                        detail_type = parsed["detail_type"]
                        detail_name = parsed["detail_name"]
                        site_or_project = parsed["site_or_project"]

                    # Update live state snapshot
                    self.current_state = {
                        "app_name": app_name,
                        "window_title": window_title,
                        "detail_type": detail_type,
                        "detail_name": detail_name,
                        "site_or_project": site_or_project,
                        "category": category,
                        "is_afk": is_afk,
                        "idle_seconds": round(idle_sec, 1),
                        "is_paused": self.is_paused,
                        "computer_name": self.computer_name,
                        "user_name": self.user_name,
                        "last_tick": datetime.now().isoformat()
                    }

                    # Log to DB
                    self.db.record_activity_tick(
                        app_name=app_name,
                        app_path=app_path,
                        window_title=window_title,
                        is_afk=is_afk,
                        category=category,
                        tick_seconds=tick_interval,
                        detail_type=detail_type,
                        detail_name=detail_name,
                        site_or_project=site_or_project,
                        computer_name=self.computer_name,
                        user_name=self.user_name
                    )

                except Exception as ex:
                    # Keep tracker resilient against transient OS errors
                    pass

            # Sleep remaining interval to maintain precise 1.0s ticks
            elapsed = time.time() - loop_start
            sleep_time = max(0.1, tick_interval - elapsed)
            self._stop_event.wait(timeout=sleep_time)

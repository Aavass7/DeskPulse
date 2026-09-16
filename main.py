"""
DeskPulse - Ultra-Lightweight Desktop Activity & Productivity Tracker.
Main entry point with Background Tracker, Local HTTP Dashboard, and Windows System Tray integration.
"""

import argparse
import os
import sys
import threading
import time
import webbrowser

from tracker.database import Database
from tracker.classifier import Classifier
from tracker.service import TrackerService
from dashboard.server import run_dashboard_server

# Optional pystray & PIL for System Tray icon
try:
    import pystray
    from PIL import Image, ImageDraw
    HAS_TRAY = True
except ImportError:
    HAS_TRAY = False


def create_tray_icon_image():
    """Generates an attractive in-memory icon with a green pulse dot."""
    img = Image.new("RGBA", (64, 64), color=(0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Outer circle (dark slate)
    draw.ellipse([4, 4, 60, 60], fill=(22, 27, 34, 255), outline=(46, 160, 67, 255), width=3)
    # Inner pulse circle (vibrant emerald green)
    draw.ellipse([20, 20, 44, 44], fill=(46, 160, 67, 255))
    # Core highlight
    draw.ellipse([27, 27, 37, 37], fill=(86, 211, 100, 255))
    return img


def open_dashboard_in_browser(port):
    url = f"http://127.0.0.1:{port}"
    webbrowser.open(url)


def main():
    parser = argparse.ArgumentParser(description="DeskPulse - Lightweight Desktop Productivity Tracker")
    parser.add_argument("--port", type=int, default=8765, help="Port for the local dashboard (default: 8765)")
    parser.add_argument("--no-browser", action="store_true", help="Do not automatically open the browser on start")
    parser.add_argument("--headless", action="store_true", help="Run in console mode without system tray icon")
    args = parser.parse_args()

    # 1. Initialize DB, Classifier, and Tracker
    db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "deskpulse.db")
    print(f"[DeskPulse] Initializing database at: {db_path}")
    db = Database(db_path)
    classifier = Classifier(db)
    tracker = TrackerService(db, classifier)

    # 2. Start Tracker Service
    print("[DeskPulse] Starting background Win32 activity tracker...")
    tracker.start()

    # 3. Start Dashboard HTTP Server
    dashboard_url = f"http://127.0.0.1:{args.port}"
    server = run_dashboard_server(db, tracker, classifier, host="127.0.0.1", port=args.port)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    print(f"[DeskPulse] Dashboard running at: {dashboard_url}")

    if not args.no_browser:
        open_dashboard_in_browser(args.port)

    # 4. System Tray or Console Loop
    use_tray = HAS_TRAY and not args.headless

    if use_tray:
        print("[DeskPulse] Running in System Tray. Right-click the DeskPulse tray icon for options.")

        def on_open_dashboard(icon, item):
            open_dashboard_in_browser(args.port)

        def on_toggle_pause(icon, item):
            is_paused = tracker.toggle_pause()
            status = "Paused" if is_paused else "Active"
            icon.title = f"DeskPulse ({status})"

        def on_exit(icon, item):
            print("\n[DeskPulse] Shutting down...")
            icon.stop()
            tracker.stop()
            server.shutdown()
            sys.exit(0)

        menu = pystray.Menu(
            pystray.MenuItem("Open Dashboard", on_open_dashboard, default=True),
            pystray.MenuItem("Pause / Resume Tracking", on_toggle_pause),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Exit DeskPulse", on_exit)
        )

        icon = pystray.Icon("DeskPulse", create_tray_icon_image(), "DeskPulse - Tracking Active", menu)
        try:
            icon.run()
        except KeyboardInterrupt:
            on_exit(icon, None)
    else:
        print("[DeskPulse] Running in Console mode. Press Ctrl+C to stop.")
        try:
            while True:
                time.sleep(1.0)
        except KeyboardInterrupt:
            print("\n[DeskPulse] Shutting down cleanly...")
            tracker.stop()
            server.shutdown()
            print("[DeskPulse] Done.")


if __name__ == "__main__":
    main()

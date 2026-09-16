"""
Ultra-lightweight local HTTP server for DeskPulse Dashboard.
Built directly with Python standard library http.server for minimal memory footprint.
"""

import http.server
import json
import mimetypes
import os
import urllib.parse
from datetime import date


class DeskPulseRequestHandler(http.server.BaseHTTPRequestHandler):
    # Set by the server initiator
    db = None
    tracker = None
    classifier = None
    static_dir = os.path.join(os.path.dirname(__file__), "static")

    def log_message(self, format, *args):
        # Suppress routine console spam for ultra-clean logging
        pass

    def _send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, PUT, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self):
        content_len = int(self.headers.get("Content-Length", 0))
        if content_len == 0:
            return {}
        post_data = self.rfile.read(content_len)
        try:
            return json.loads(post_data.decode("utf-8"))
        except Exception:
            return {}

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, PUT, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        # 1. API routes
        if path == "/api/status":
            live_status = self.tracker.get_live_status()
            today_str = date.today().isoformat()
            summary = self.db.get_day_summary(today_str)
            live_status["today_score"] = summary["productivity_score"]
            live_status["today_total_seconds"] = summary["total_seconds"]
            live_status["today_productive_seconds"] = summary["productive_seconds"]
            self._send_json(live_status)
            return

        elif path == "/api/summary":
            target_date = query.get("date", [date.today().isoformat()])[0]
            summary = self.db.get_day_summary(target_date)
            self._send_json(summary)
            return

        elif path == "/api/timeline":
            target_date = query.get("date", [date.today().isoformat()])[0]
            timeline = self.db.get_timeline(target_date)
            self._send_json(timeline)
            return

        elif path == "/api/rules":
            rules = self.db.get_rules()
            self._send_json(rules)
            return

        elif path == "/api/app-details":
            app_name = query.get("app", [""])[0]
            target_date = query.get("date", [date.today().isoformat()])[0]
            details = self.db.get_app_details(app_name, target_date)
            self._send_json(details)
            return

        elif path == "/api/export":
            target_date = query.get("date", [date.today().isoformat()])[0]
            timeline = self.db.get_timeline(target_date)
            self._send_json({"date": target_date, "activities": timeline})
            return

        # 2. Static file serving
        if path == "/" or path == "":
            rel_path = "index.html"
        else:
            rel_path = path.lstrip("/")

        file_path = os.path.abspath(os.path.join(self.static_dir, rel_path))

        # Ensure security against directory traversal
        if not file_path.startswith(self.static_dir) or not os.path.exists(file_path) or os.path.isdir(file_path):
            self.send_error(404, "File Not Found")
            return

        mime_type, _ = mimetypes.guess_type(file_path)
        if not mime_type:
            mime_type = "application/octet-stream"

        try:
            with open(file_path, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", mime_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self.send_header("Pragma", "no-cache")
            self.send_header("Expires", "0")
            self.end_headers()
            self.wfile.write(content)
        except Exception as e:
            self.send_error(500, f"Internal Error: {e}")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/rules":
            body = self._read_json_body()
            rule_type = body.get("rule_type", "app")
            pattern = body.get("pattern", "").strip()
            category = body.get("category", "neutral").strip()

            if not pattern or category not in ("productive", "neutral", "distracting"):
                self._send_json({"error": "Invalid rule data"}, status=400)
                return

            rule_id = self.db.add_rule(rule_type, pattern, category)
            self.classifier.reload_rules()
            # Optionally reclassify
            self.db.reclassify_all_activities(self.classifier.classify)
            self._send_json({"success": True, "id": rule_id})
            return

        elif path == "/api/control":
            body = self._read_json_body()
            action = body.get("action")
            if action == "pause":
                self.tracker.pause()
            elif action == "resume":
                self.tracker.resume()
            elif action == "toggle":
                self.tracker.toggle_pause()
            elif action == "set_afk_timeout":
                timeout = float(body.get("timeout", 180))
                self.tracker.set_afk_timeout(timeout)

            self._send_json({"success": True, "status": self.tracker.get_live_status()})
            return

        elif path == "/api/reclassify":
            count = self.db.reclassify_all_activities(self.classifier.classify)
            self._send_json({"success": True, "reclassified_count": count})
            return

        self.send_error(404, "Endpoint Not Found")

    def do_DELETE(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path.startswith("/api/rules/"):
            try:
                rule_id = int(path.split("/")[-1])
                self.db.delete_rule(rule_id)
                self.classifier.reload_rules()
                self.db.reclassify_all_activities(self.classifier.classify)
                self._send_json({"success": True})
            except Exception as e:
                self._send_json({"error": str(e)}, status=400)
            return

        self.send_error(404, "Endpoint Not Found")


def run_dashboard_server(db, tracker, classifier, host="127.0.0.1", port=8765):
    DeskPulseRequestHandler.db = db
    DeskPulseRequestHandler.tracker = tracker
    DeskPulseRequestHandler.classifier = classifier

    server_address = (host, port)
    httpd = http.server.ThreadingHTTPServer(server_address, DeskPulseRequestHandler)
    return httpd

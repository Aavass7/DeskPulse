"""
Comprehensive test suite for DeskPulse tracker.
"""

import os
import sys
import tempfile
import time
import unittest
import urllib.request
import json
import threading

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tracker.win32_monitor import get_foreground_window_info, get_idle_duration_seconds
from tracker.database import Database
from tracker.classifier import Classifier
from tracker.service import TrackerService
from dashboard.server import run_dashboard_server


from tracker.detail_parser import parse_activity_detail


class TestDetailParser(unittest.TestCase):
    def test_excel_detail(self):
        detail = parse_activity_detail("excel.exe", "Q3_Financial_Model.xlsx - Excel")
        self.assertEqual(detail["detail_type"], "file")
        self.assertEqual(detail["detail_name"], "Q3_Financial_Model.xlsx")

        detail_ro = parse_activity_detail("excel.exe", "Budget.xlsx [Read-Only] - Excel")
        self.assertEqual(detail_ro["detail_name"], "Budget.xlsx")

    def test_chrome_detail(self):
        detail = parse_activity_detail("chrome.exe", "Building AI in Python - YouTube - Google Chrome")
        self.assertEqual(detail["detail_type"], "tab")
        self.assertEqual(detail["detail_name"], "Building AI in Python - YouTube")
        self.assertEqual(detail["site_or_project"], "YouTube")

    def test_edge_detail(self):
        detail = parse_activity_detail("msedge.exe", "FastAPI Docs - Microsoft Edge")
        self.assertEqual(detail["detail_type"], "tab")
        self.assertEqual(detail["detail_name"], "FastAPI Docs")

    def test_word_and_vscode(self):
        detail_word = parse_activity_detail("winword.exe", "Product_Spec.docx - Word")
        self.assertEqual(detail_word["detail_name"], "Product_Spec.docx")

        detail_code = parse_activity_detail("code.exe", "● main.py - App Tracker - Visual Studio Code")
        self.assertEqual(detail_code["detail_name"], "main.py")
        self.assertEqual(detail_code["site_or_project"], "App Tracker")


class TestWin32Monitor(unittest.TestCase):
    def test_foreground_window_info(self):
        info = get_foreground_window_info()
        self.assertIsInstance(info, dict)
        self.assertIn("app_name", info)
        self.assertIn("title", info)
        self.assertIn("pid", info)

    def test_idle_duration(self):
        idle = get_idle_duration_seconds()
        self.assertIsInstance(idle, float)
        self.assertGreaterEqual(idle, 0.0)


class TestDatabaseAndClassifier(unittest.TestCase):
    def setUp(self):
        self.temp_db_fd, self.temp_db_path = tempfile.mkstemp(suffix=".db")
        os.close(self.temp_db_fd)
        self.db = Database(self.temp_db_path)
        self.classifier = Classifier(self.db)

    def tearDown(self):
        try:
            os.remove(self.temp_db_path)
        except Exception:
            pass

    def test_classifier_defaults(self):
        # Productive apps
        self.assertEqual(self.classifier.classify("code.exe", "test.py - VS Code"), "productive")
        self.assertEqual(self.classifier.classify("windowsterminal.exe", "PowerShell"), "productive")
        # Distracting apps
        self.assertEqual(self.classifier.classify("steam.exe", "Steam"), "distracting")
        # Title precedence for browsers
        self.assertEqual(self.classifier.classify("chrome.exe", "YouTube - Video"), "distracting")
        self.assertEqual(self.classifier.classify("msedge.exe", "Pull Requests · github/repo"), "productive")
        # Neutral app
        self.assertEqual(self.classifier.classify("explorer.exe", "File Explorer"), "neutral")

    def test_record_and_summary(self):
        # Record 10 seconds of productive coding
        for _ in range(10):
            self.db.record_activity_tick("code.exe", "C:/VSCode/code.exe", "main.py", False, "productive", 1.0)

        # Record 5 seconds of distracting video
        for _ in range(5):
            self.db.record_activity_tick("chrome.exe", "C:/Chrome/chrome.exe", "Funny Cat - YouTube", False, "distracting", 1.0)

        today_str = time.strftime("%Y-%m-%d")
        summary = self.db.get_day_summary(today_str)

        self.assertGreaterEqual(summary["productive_seconds"], 10.0)
        self.assertGreaterEqual(summary["distracting_seconds"], 5.0)
        self.assertGreater(summary["productivity_score"], 50.0)
        self.assertEqual(len(summary["top_apps"]), 2)

        timeline = self.db.get_timeline(today_str)
        self.assertGreaterEqual(len(timeline), 2)

    def test_granular_tab_and_file_tracking(self):
        today_str = time.strftime("%Y-%m-%d")

        # Record 15 seconds in Excel on Budget.xlsx
        for _ in range(15):
            self.db.record_activity_tick(
                "excel.exe", "C:/Excel.exe", "Budget.xlsx - Excel", False, "productive", 1.0,
                detail_type="file", detail_name="Budget.xlsx", site_or_project="Excel Workbook"
            )

        # Record 20 seconds in Excel on Inventory.xlsx
        for _ in range(20):
            self.db.record_activity_tick(
                "excel.exe", "C:/Excel.exe", "Inventory.xlsx - Excel", False, "productive", 1.0,
                detail_type="file", detail_name="Inventory.xlsx", site_or_project="Excel Workbook"
            )

        excel_details = self.db.get_app_details("excel.exe", today_str)
        self.assertEqual(len(excel_details), 2)
        names = [d["detail_name"] for d in excel_details]
        self.assertIn("Budget.xlsx", names)
        self.assertIn("Inventory.xlsx", names)

    def test_rules_crud(self):
        rule_id = self.db.add_rule("app", "customapp.exe", "productive")
        self.classifier.reload_rules()
        self.assertEqual(self.classifier.classify("customapp.exe", "Custom App"), "productive")

        self.db.delete_rule(rule_id)
        self.classifier.reload_rules()
        self.assertEqual(self.classifier.classify("customapp.exe", "Custom App"), "uncategorized")


    def test_multi_computer_isolation_and_filtering(self):
        today_str = time.strftime("%Y-%m-%d")

        # Record activities for Computer A
        for _ in range(5):
            self.db.record_activity_tick(
                "code.exe", "C:/code.exe", "test.py", False, "productive", 1.0,
                computer_name="WORK-PC", user_name="Alice"
            )

        # Record activities for Computer B
        for _ in range(3):
            self.db.record_activity_tick(
                "excel.exe", "C:/excel.exe", "finance.xlsx", False, "productive", 1.0,
                computer_name="HOME-LAPTOP", user_name="Bob"
            )

        # Check get_computers
        computers = self.db.get_computers()
        comp_names = [c["computer_name"] for c in computers]
        self.assertIn("WORK-PC", comp_names)
        self.assertIn("HOME-LAPTOP", comp_names)

        # Check filtered summary
        work_summary = self.db.get_day_summary(today_str, computer_name="WORK-PC")
        self.assertEqual(work_summary["computer_name"], "WORK-PC")
        self.assertGreaterEqual(work_summary["productive_seconds"], 5.0)
        self.assertEqual(len(work_summary["top_apps"]), 1)
        self.assertEqual(work_summary["top_apps"][0]["app_name"], "code.exe")

        home_summary = self.db.get_day_summary(today_str, computer_name="HOME-LAPTOP")
        self.assertEqual(home_summary["computer_name"], "HOME-LAPTOP")
        self.assertGreaterEqual(home_summary["productive_seconds"], 3.0)
        self.assertEqual(len(home_summary["top_apps"]), 1)
        self.assertEqual(home_summary["top_apps"][0]["app_name"], "excel.exe")

        combined_summary = self.db.get_day_summary(today_str)
        self.assertEqual(combined_summary["computer_name"], "all")
        self.assertGreaterEqual(combined_summary["productive_seconds"], 8.0)
        self.assertEqual(len(combined_summary["top_apps"]), 2)

        # Check timeline filtering
        work_timeline = self.db.get_timeline(today_str, computer_name="WORK-PC")
        for row in work_timeline:
            self.assertEqual(row["computer_name"], "WORK-PC")


class TestSystemInfo(unittest.TestCase):
    def test_identity_detection(self):
        from tracker.system_info import get_computer_name, get_username
        comp = get_computer_name()
        user = get_username()
        self.assertIsInstance(comp, str)
        self.assertGreater(len(comp), 0)
        self.assertIsInstance(user, str)
        self.assertGreater(len(user), 0)


class TestDashboardServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_db_fd, cls.temp_db_path = tempfile.mkstemp(suffix=".db")
        os.close(cls.temp_db_fd)
        cls.db = Database(cls.temp_db_path)
        cls.classifier = Classifier(cls.db)
        cls.tracker = TrackerService(cls.db, cls.classifier)
        cls.port = 18765
        cls.server = run_dashboard_server(cls.db, cls.tracker, cls.classifier, host="127.0.0.1", port=cls.port)
        cls.server_thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.server_thread.start()
        time.sleep(0.5)

    @classmethod
    def tearDownClass(cls):
        cls.tracker.stop()
        cls.server.shutdown()
        try:
            os.remove(cls.temp_db_path)
        except Exception:
            pass

    def test_status_endpoint(self):
        req = urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/status")
        self.assertEqual(req.status, 200)
        data = json.loads(req.read().decode("utf-8"))
        self.assertIn("is_paused", data)
        self.assertIn("today_score", data)
        self.assertIn("computer_name", data)

    def test_computers_endpoint(self):
        req = urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/computers")
        self.assertEqual(req.status, 200)
        data = json.loads(req.read().decode("utf-8"))
        self.assertIn("current_computer", data)
        self.assertIn("computers", data)
        self.assertIsInstance(data["computers"], list)

    def test_summary_and_timeline_endpoints(self):
        req = urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/summary")
        self.assertEqual(req.status, 200)
        data = json.loads(req.read().decode("utf-8"))
        self.assertIn("productivity_score", data)
        self.assertIn("top_apps", data)

        req_timeline = urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/timeline")
        self.assertEqual(req_timeline.status, 200)
        data_timeline = json.loads(req_timeline.read().decode("utf-8"))
        self.assertIsInstance(data_timeline, list)

    def test_app_details_endpoint(self):
        req = urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/app-details?app=chrome.exe")
        self.assertEqual(req.status, 200)
        data = json.loads(req.read().decode("utf-8"))
        self.assertIsInstance(data, list)

    def test_static_html(self):
        req = urllib.request.urlopen(f"http://127.0.0.1:{self.port}/")
        self.assertEqual(req.status, 200)
        content = req.read().decode("utf-8")
        self.assertIn("DeskPulse", content)


if __name__ == "__main__":
    unittest.main()



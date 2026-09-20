"""
SQLite database storage for DeskPulse.
Designed for minimal disk writes, WAL mode, and fast indexing.
"""

import sqlite3
import os
from datetime import datetime, date

DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "deskpulse.db")

DEFAULT_RULES = [
    # Coding & Development (Productive)
    ("app", "code.exe", "productive"),
    ("app", "devenv.exe", "productive"),
    ("app", "pycharm64.exe", "productive"),
    ("app", "idea64.exe", "productive"),
    ("app", "webstorm64.exe", "productive"),
    ("app", "cursor.exe", "productive"),
    ("app", "windsurf.exe", "productive"),
    ("app", "windowsterminal.exe", "productive"),
    ("app", "cmd.exe", "productive"),
    ("app", "powershell.exe", "productive"),
    ("app", "pwsh.exe", "productive"),
    ("app", "git-bash.exe", "productive"),
    
    # Design & Knowledge Management (Productive)
    ("app", "figma.exe", "productive"),
    ("app", "notion.exe", "productive"),
    ("app", "obsidian.exe", "productive"),
    ("app", "slack.exe", "productive"),
    ("app", "teams.exe", "productive"),
    ("app", "zoom.exe", "productive"),
    ("app", "winword.exe", "productive"),
    ("app", "excel.exe", "productive"),
    ("app", "powerpnt.exe", "productive"),
    ("app", "acrobat.exe", "productive"),

    # Title keywords for browser productivity
    ("title_contains", "github", "productive"),
    ("title_contains", "gitlab", "productive"),
    ("title_contains", "stack overflow", "productive"),
    ("title_contains", "chatgpt", "productive"),
    ("title_contains", "claude", "productive"),
    ("title_contains", "gemini", "productive"),
    ("title_contains", "documentation", "productive"),
    ("title_contains", "jira", "productive"),
    ("title_contains", "confluence", "productive"),

    # Distracting (Gaming & Social Media / Video)
    ("app", "steam.exe", "distracting"),
    ("app", "epicgameslauncher.exe", "distracting"),
    ("app", "riotclientux.exe", "distracting"),
    ("app", "battle.net.exe", "distracting"),
    ("title_contains", "youtube", "distracting"),
    ("title_contains", "netflix", "distracting"),
    ("title_contains", "twitch.tv", "distracting"),
    ("title_contains", "reddit", "distracting"),
    ("title_contains", "twitter", "distracting"),
    ("title_contains", "x.com", "distracting"),
    ("title_contains", "instagram", "distracting"),
    ("title_contains", "tiktok", "distracting"),
    ("title_contains", "facebook", "distracting"),

    # System & Utilities (Neutral)
    ("app", "explorer.exe", "neutral"),
    ("app", "settings.exe", "neutral"),
    ("app", "systemsettings.exe", "neutral"),
    ("app", "taskmgr.exe", "neutral"),
    ("app", "calculatorapp.exe", "neutral"),
    ("app", "calc.exe", "neutral"),
    ("app", "1password.exe", "neutral"),
    ("app", "bitwarden.exe", "neutral"),
]


class Database:
    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL;")  # High concurrency & performance
        conn.execute("PRAGMA synchronous = NORMAL;")
        return conn

    def _init_db(self):
        with self._get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS activities (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    app_name TEXT NOT NULL,
                    app_path TEXT,
                    window_title TEXT,
                    start_time TEXT NOT NULL,
                    end_time TEXT NOT NULL,
                    duration_seconds REAL NOT NULL,
                    is_afk INTEGER DEFAULT 0,
                    category TEXT DEFAULT 'uncategorized',
                    date TEXT NOT NULL,
                    detail_type TEXT DEFAULT 'window',
                    detail_name TEXT DEFAULT '',
                    site_or_project TEXT DEFAULT '',
                    computer_name TEXT DEFAULT '',
                    user_name TEXT DEFAULT ''
                );
            """)

            # Safe auto-migration for existing databases
            cursor = conn.execute("PRAGMA table_info(activities);")
            columns = [row["name"] for row in cursor.fetchall()]
            if "detail_type" not in columns:
                conn.execute("ALTER TABLE activities ADD COLUMN detail_type TEXT DEFAULT 'window';")
            if "detail_name" not in columns:
                conn.execute("ALTER TABLE activities ADD COLUMN detail_name TEXT DEFAULT '';")
            if "site_or_project" not in columns:
                conn.execute("ALTER TABLE activities ADD COLUMN site_or_project TEXT DEFAULT '';")
            if "computer_name" not in columns:
                conn.execute("ALTER TABLE activities ADD COLUMN computer_name TEXT DEFAULT '';")
            if "user_name" not in columns:
                conn.execute("ALTER TABLE activities ADD COLUMN user_name TEXT DEFAULT '';")

            # Backfill existing activities with empty computer_name to current machine identity
            try:
                from tracker.system_info import get_computer_name, get_username
                default_pc = get_computer_name()
                default_user = get_username()
                conn.execute("UPDATE activities SET computer_name = ? WHERE computer_name IS NULL OR computer_name = '';", (default_pc,))
                conn.execute("UPDATE activities SET user_name = ? WHERE user_name IS NULL OR user_name = '';", (default_user,))
            except Exception:
                pass

            conn.execute("""
                CREATE TABLE IF NOT EXISTS rules (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    rule_type TEXT NOT NULL,  -- 'app' or 'title_contains'
                    pattern TEXT NOT NULL,
                    category TEXT NOT NULL,   -- 'productive', 'neutral', 'distracting'
                    created_at TEXT NOT NULL
                );
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
            """)

            # Indexes for instant dashboard queries
            conn.execute("CREATE INDEX IF NOT EXISTS idx_activities_date ON activities(date);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_activities_app ON activities(app_name);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_activities_category ON activities(category);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_activities_computer ON activities(computer_name);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_activities_date_computer ON activities(date, computer_name);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_rules_type ON rules(rule_type);")

            # Seed default rules if empty
            cursor = conn.execute("SELECT COUNT(*) FROM rules;")
            if cursor.fetchone()[0] == 0:
                now_iso = datetime.now().isoformat()
                conn.executemany(
                    "INSERT INTO rules (rule_type, pattern, category, created_at) VALUES (?, ?, ?, ?);",
                    [(r_type, pat.lower(), cat, now_iso) for r_type, pat, cat in DEFAULT_RULES]
                )

            # Seed default settings
            conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('afk_timeout_seconds', '180');")
            conn.execute("INSERT OR IGNORE INTO settings (key, value) VALUES ('is_tracking_paused', '0');")
            conn.commit()

    def get_setting(self, key: str, default: str = "") -> str:
        with self._get_connection() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = ?;", (key,)).fetchone()
            return row["value"] if row else default

    def set_setting(self, key: str, value: str):
        with self._get_connection() as conn:
            conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?);", (key, str(value)))
            conn.commit()

    def get_rules(self):
        with self._get_connection() as conn:
            rows = conn.execute("SELECT id, rule_type, pattern, category, created_at FROM rules ORDER BY id ASC;").fetchall()
            return [dict(r) for r in rows]

    def add_rule(self, rule_type: str, pattern: str, category: str):
        with self._get_connection() as conn:
            now_iso = datetime.now().isoformat()
            cursor = conn.execute(
                "INSERT INTO rules (rule_type, pattern, category, created_at) VALUES (?, ?, ?, ?);",
                (rule_type, pattern.strip().lower(), category.lower(), now_iso)
            )
            conn.commit()
            return cursor.lastrowid

    def delete_rule(self, rule_id: int):
        with self._get_connection() as conn:
            conn.execute("DELETE FROM rules WHERE id = ?;", (rule_id,))
            conn.commit()

    def update_rule(self, rule_id: int, category: str):
        with self._get_connection() as conn:
            conn.execute("UPDATE rules SET category = ? WHERE id = ?;", (category.lower(), rule_id))
            conn.commit()

    def record_activity_tick(self, app_name: str, app_path: str, window_title: str, is_afk: bool, category: str, tick_seconds: float = 1.0, detail_type: str = "window", detail_name: str = "", site_or_project: str = "", computer_name: str = "", user_name: str = ""):
        """
        Efficient continuous logging:
        If the last recorded activity for this specific computer matches the current app, detail (file/tab), and AFK status,
        and ended within the last 5 seconds, simply extends the duration and end_time.
        Otherwise, inserts a new activity row.
        """
        if not computer_name:
            try:
                from tracker.system_info import get_computer_name
                computer_name = get_computer_name()
            except Exception:
                computer_name = "Unknown-PC"

        if not user_name:
            try:
                from tracker.system_info import get_username
                user_name = get_username()
            except Exception:
                user_name = "Unknown-User"

        now = datetime.now()
        now_iso = now.isoformat(timespec="seconds")
        today_str = now.strftime("%Y-%m-%d")
        is_afk_int = 1 if is_afk else 0

        with self._get_connection() as conn:
            last_row = conn.execute(
                "SELECT id, app_name, window_title, detail_name, end_time, duration_seconds, is_afk, computer_name FROM activities WHERE computer_name = ? ORDER BY id DESC LIMIT 1;",
                (computer_name,)
            ).fetchone()

            if last_row and (
                last_row["app_name"] == app_name and
                last_row["detail_name"] == detail_name and
                last_row["is_afk"] == is_afk_int
            ):
                # Check if it was updated recently (within 6 seconds)
                try:
                    last_end = datetime.fromisoformat(last_row["end_time"])
                    diff = (now - last_end).total_seconds()
                except Exception:
                    diff = 999.0

                if diff <= 6.0:
                    new_duration = last_row["duration_seconds"] + tick_seconds
                    conn.execute(
                        "UPDATE activities SET end_time = ?, duration_seconds = ?, category = ?, window_title = ?, user_name = ? WHERE id = ?;",
                        (now_iso, new_duration, category, window_title, user_name, last_row["id"])
                    )
                    conn.commit()
                    return last_row["id"]

            # Otherwise, insert new session
            cursor = conn.execute("""
                INSERT INTO activities (app_name, app_path, window_title, start_time, end_time, duration_seconds, is_afk, category, date, detail_type, detail_name, site_or_project, computer_name, user_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """, (app_name, app_path, window_title, now_iso, now_iso, tick_seconds, is_afk_int, category, today_str, detail_type, detail_name, site_or_project, computer_name, user_name))
            conn.commit()
            return cursor.lastrowid

    def get_computers(self):
        """
        Returns list of distinct computers that have logged activities.
        """
        with self._get_connection() as conn:
            rows = conn.execute("""
                SELECT computer_name, 
                       MAX(user_name) as user_name,
                       COUNT(id) as total_activities, 
                       SUM(duration_seconds) as total_seconds,
                       MIN(date) as first_seen_date,
                       MAX(end_time) as last_seen
                FROM activities
                WHERE computer_name IS NOT NULL AND computer_name != ''
                GROUP BY computer_name
                ORDER BY last_seen DESC;
            """).fetchall()
            return [dict(r) for r in rows]

    def get_timeline(self, target_date: str = None, computer_name: str = None):
        """
        Returns chronological list of activities for a given date with tab/file details,
        optionally filtered by computer_name.
        """
        if not target_date:
            target_date = date.today().isoformat()

        query = """
            SELECT id, app_name, window_title, start_time, end_time, duration_seconds, is_afk, category,
                   detail_type, detail_name, site_or_project, computer_name, user_name
            FROM activities
            WHERE date = ?
        """
        params = [target_date]
        if computer_name:
            query += " AND computer_name = ?"
            params.append(computer_name)

        query += " ORDER BY start_time ASC;"

        with self._get_connection() as conn:
            rows = conn.execute(query, tuple(params)).fetchall()
            return [dict(r) for r in rows]

    def get_app_details(self, app_name: str, target_date: str = None, computer_name: str = None):
        """
        Returns granular breakdown of all files or tabs used within a specific application on a given date,
        optionally filtered by computer_name.
        """
        if not target_date:
            target_date = date.today().isoformat()

        query = """
            SELECT detail_name, detail_type, site_or_project, category,
                   SUM(duration_seconds) as total_seconds,
                   COUNT(id) as session_count
            FROM activities
            WHERE date = ? AND app_name = ? AND is_afk = 0 AND detail_name != ''
        """
        params = [target_date, app_name.lower()]
        if computer_name:
            query += " AND computer_name = ?"
            params.append(computer_name)

        query += """
            GROUP BY detail_name, detail_type, category
            ORDER BY total_seconds DESC;
        """

        with self._get_connection() as conn:
            rows = conn.execute(query, tuple(params)).fetchall()
            return [dict(r) for r in rows]

    def get_day_summary(self, target_date: str = None, computer_name: str = None):
        """
        Computes day metrics: total time, breakdown by category, productivity score, top apps, hourly activity,
        optionally filtered by computer_name.
        """
        if not target_date:
            target_date = date.today().isoformat()

        comp_filter = " AND computer_name = ?" if computer_name else ""
        comp_param = [computer_name] if computer_name else []

        with self._get_connection() as conn:
            # 1. Category Breakdown
            cat_query = f"""
                SELECT category, is_afk, SUM(duration_seconds) as total_seconds
                FROM activities
                WHERE date = ? {comp_filter}
                GROUP BY category, is_afk;
            """
            cat_rows = conn.execute(cat_query, (target_date, *comp_param)).fetchall()

            total_seconds = 0.0
            productive_seconds = 0.0
            neutral_seconds = 0.0
            distracting_seconds = 0.0
            uncategorized_seconds = 0.0
            afk_seconds = 0.0

            for r in cat_rows:
                dur = float(r["total_seconds"] or 0)
                total_seconds += dur
                if r["is_afk"] == 1:
                    afk_seconds += dur
                else:
                    cat = r["category"]
                    if cat == "productive":
                        productive_seconds += dur
                    elif cat == "distracting":
                        distracting_seconds += dur
                    elif cat == "neutral":
                        neutral_seconds += dur
                    else:
                        uncategorized_seconds += dur

            active_seconds = productive_seconds + neutral_seconds + distracting_seconds + uncategorized_seconds
            # Productivity score formula:
            # (Productive + (Neutral * 0.5)) / Active Time * 100 (or 0 if no active time)
            if active_seconds > 0:
                productivity_score = round(((productive_seconds + (neutral_seconds * 0.5)) / active_seconds) * 100, 1)
            else:
                productivity_score = 0.0

            # 2. Top Apps (grouped by app_name with primary category)
            subquery_comp = " AND a2.computer_name = ?" if computer_name else ""
            app_query = f"""
                SELECT app_name, 
                       SUM(duration_seconds) as total_seconds, 
                       COUNT(id) as session_count,
                       (SELECT a2.category FROM activities a2 
                        WHERE a2.date = ? {subquery_comp} AND a2.app_name = activities.app_name AND a2.is_afk = 0 
                        GROUP BY a2.category ORDER BY SUM(a2.duration_seconds) DESC LIMIT 1) as primary_category
                FROM activities
                WHERE date = ? AND is_afk = 0 {comp_filter}
                GROUP BY app_name
                ORDER BY total_seconds DESC
                LIMIT 15;
            """
            params = [target_date, *comp_param, target_date, *comp_param]
            app_rows = conn.execute(app_query, tuple(params)).fetchall()

            top_apps = []
            for r in app_rows:
                top_apps.append({
                    "app_name": r["app_name"],
                    "category": r["primary_category"] or "neutral",
                    "total_seconds": round(float(r["total_seconds"]), 1),
                    "percentage": round((float(r["total_seconds"]) / max(1.0, active_seconds)) * 100, 1)
                })

            # 3. Hourly Breakdown (00 to 23 hours)
            hourly_query = f"""
                SELECT start_time, duration_seconds, category, is_afk
                FROM activities
                WHERE date = ? {comp_filter};
            """
            act_rows = conn.execute(hourly_query, (target_date, *comp_param)).fetchall()

            hourly = [{"hour": h, "productive": 0.0, "neutral": 0.0, "distracting": 0.0, "afk": 0.0} for h in range(24)]
            for r in act_rows:
                try:
                    dt = datetime.fromisoformat(r["start_time"])
                    h = dt.hour
                    dur_min = r["duration_seconds"] / 60.0
                    if r["is_afk"] == 1:
                        hourly[h]["afk"] += dur_min
                    else:
                        cat = r["category"]
                        if cat in ("productive", "neutral", "distracting"):
                            hourly[h][cat] += dur_min
                        else:
                            hourly[h]["neutral"] += dur_min
                except Exception:
                    pass

            for h_data in hourly:
                h_data["productive"] = round(h_data["productive"], 1)
                h_data["neutral"] = round(h_data["neutral"], 1)
                h_data["distracting"] = round(h_data["distracting"], 1)
                h_data["afk"] = round(h_data["afk"], 1)

            return {
                "date": target_date,
                "computer_name": computer_name or "all",
                "total_seconds": round(total_seconds, 1),
                "active_seconds": round(active_seconds, 1),
                "productive_seconds": round(productive_seconds, 1),
                "neutral_seconds": round(neutral_seconds, 1),
                "distracting_seconds": round(distracting_seconds, 1),
                "uncategorized_seconds": round(uncategorized_seconds, 1),
                "afk_seconds": round(afk_seconds, 1),
                "productivity_score": productivity_score,
                "top_apps": top_apps,
                "hourly": hourly
            }

    def reclassify_all_activities(self, classifier_func):
        """
        Reclassifies all existing activities based on the latest rules.
        """
        with self._get_connection() as conn:
            rows = conn.execute("SELECT id, app_name, window_title FROM activities;").fetchall()
            updates = []
            for r in rows:
                new_cat = classifier_func(r["app_name"], r["window_title"])
                updates.append((new_cat, r["id"]))

            conn.executemany("UPDATE activities SET category = ? WHERE id = ?;", updates)
            conn.commit()
            return len(updates)

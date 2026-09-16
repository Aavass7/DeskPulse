"""
Productivity Classifier.
Matches app names and window titles against user rules with in-memory caching.
"""

from typing import List, Dict, Tuple


class Classifier:
    def __init__(self, database):
        self.db = database
        self.app_rules: Dict[str, str] = {}
        self.title_rules: List[Tuple[str, str]] = []
        self.reload_rules()

    def reload_rules(self):
        """Loads and prepares rules for O(1) app lookup and fast substring searches."""
        rules = self.db.get_rules()
        app_rules = {}
        title_rules = []

        for r in rules:
            rule_type = r["rule_type"]
            pattern = r["pattern"].strip().lower()
            category = r["category"].strip().lower()

            if rule_type == "app":
                app_rules[pattern] = category
            elif rule_type == "title_contains":
                title_rules.append((pattern, category))

        self.app_rules = app_rules
        self.title_rules = title_rules

    def classify(self, app_name: str, window_title: str) -> str:
        """
        Determines the productivity category: 'productive', 'neutral', 'distracting', or 'uncategorized'.
        Title rules take precedence because browser titles (e.g. YouTube vs GitHub in Chrome)
        provide high-fidelity context.
        """
        app_lower = (app_name or "").lower().strip()
        title_lower = (window_title or "").lower().strip()

        # 1. Check title rules first (allows differentiating browser tabs)
        if title_lower:
            for pattern, category in self.title_rules:
                if pattern in title_lower:
                    return category

        # 2. Check direct app rule
        if app_lower in self.app_rules:
            return self.app_rules[app_lower]

        # 3. Check partial app name without .exe
        app_stem = app_lower.replace(".exe", "")
        if app_stem in self.app_rules:
            return self.app_rules[app_stem]

        # Default fallback
        return "uncategorized"

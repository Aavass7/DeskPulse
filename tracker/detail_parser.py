"""
Detail parser for extracting granular file and tab names from window titles.
Supports Excel, Word, PowerPoint, Chrome, Edge, Firefox, Brave, VS Code, PDFs, and more.
"""

import re
from typing import Dict, Any


def parse_activity_detail(app_name: str, window_title: str) -> Dict[str, Any]:
    """
    Parses application name and window title into granular details:
    - detail_type: 'file', 'tab', 'project', 'system', 'window'
    - detail_name: Clean file name (e.g. 'Budget_2026.xlsx') or tab title (e.g. 'Pull Requests · GitHub')
    - site_or_project: Specific website domain or workspace folder
    """
    app = (app_name or "").lower().strip()
    raw = (window_title or "").strip()

    if not raw or raw in ("Desktop / Idle", "No Active Window", "Active Window", "Desktop"):
        return {
            "detail_type": "system",
            "detail_name": "Desktop / Idle",
            "site_or_project": "Windows"
        }

    # 1. Microsoft Excel
    if "excel" in app:
        # Formats: "Budget_2026.xlsx - Excel", "Sales.xlsx [Read-Only] - Excel", "Book1 - Saved to OneDrive - Excel"
        clean = re.sub(r"\s*-\s*Saved to OneDrive\s*", "", raw, flags=re.IGNORECASE)
        m = re.match(r"^(.*?)\s*(?:\[.*?\])?\s*-\s*Excel", clean, re.IGNORECASE)
        file_name = m.group(1).strip() if m else clean.replace("- Excel", "").strip()
        if not file_name:
            file_name = "Workbook"
        return {
            "detail_type": "file",
            "detail_name": file_name,
            "site_or_project": "Excel Workbook"
        }

    # 2. Microsoft Word
    if "winword" in app or (app == "word.exe"):
        clean = re.sub(r"\s*-\s*Saved to OneDrive\s*", "", raw, flags=re.IGNORECASE)
        m = re.match(r"^(.*?)\s*(?:\[.*?\])?\s*-\s*Word", clean, re.IGNORECASE)
        file_name = m.group(1).strip() if m else clean.replace("- Word", "").strip()
        if not file_name:
            file_name = "Document"
        return {
            "detail_type": "file",
            "detail_name": file_name,
            "site_or_project": "Word Document"
        }

    # 3. Microsoft PowerPoint
    if "powerpnt" in app or "powerpoint" in app:
        clean = re.sub(r"\s*-\s*Saved to OneDrive\s*", "", raw, flags=re.IGNORECASE)
        m = re.match(r"^(.*?)\s*(?:\[.*?\])?\s*-\s*PowerPoint", clean, re.IGNORECASE)
        file_name = m.group(1).strip() if m else clean.replace("- PowerPoint", "").strip()
        if not file_name:
            file_name = "Presentation"
        return {
            "detail_type": "file",
            "detail_name": file_name,
            "site_or_project": "PowerPoint Deck"
        }

    # 4. Web Browsers (Chrome, Edge, Firefox, Brave, Opera, Vivaldi)
    browser_patterns = [
        (r"\s*-\s*Google Chrome$", "Google Chrome"),
        (r"\s*-\s*Work\s*-\s*Microsoft\s*Edge$", "Microsoft Edge"),
        (r"\s*-\s*Personal\s*-\s*Microsoft\s*Edge$", "Microsoft Edge"),
        (r"\s*-\s*Microsoft\s*Edge$", "Microsoft Edge"),
        (r"\s*—\s*Mozilla Firefox$", "Firefox"),
        (r"\s*-\s*Brave$", "Brave"),
        (r"\s*-\s*Opera$", "Opera"),
        (r"\s*-\s*Vivaldi$", "Vivaldi")
    ]
    is_browser = any(b in app for b in ["chrome", "msedge", "edge", "firefox", "brave", "opera", "vivaldi"])
    if is_browser:
        clean_tab = raw
        browser_name = "Browser"
        for pattern, b_name in browser_patterns:
            if re.search(pattern, clean_tab, flags=re.IGNORECASE):
                clean_tab = re.sub(pattern, "", clean_tab, flags=re.IGNORECASE).strip()
                browser_name = b_name
                break

        # Detect known web services / domains from tab title
        site = None
        common_sites = [
            ("YouTube", "YouTube"),
            ("GitHub", "GitHub"),
            ("GitLab", "GitLab"),
            ("Stack Overflow", "Stack Overflow"),
            ("ChatGPT", "ChatGPT"),
            ("Claude", "Claude"),
            ("Gemini", "Gemini AI"),
            ("Gmail", "Google Mail"),
            ("Google Docs", "Google Docs"),
            ("Google Sheets", "Google Sheets"),
            ("Google Drive", "Google Drive"),
            ("Google Search", "Google Search"),
            ("Notion", "Notion"),
            ("Figma", "Figma"),
            ("LinkedIn", "LinkedIn"),
            ("Twitter", "Twitter / X"),
            ("X.com", "Twitter / X"),
            ("Reddit", "Reddit"),
            ("Netflix", "Netflix"),
            ("Twitch", "Twitch"),
            ("Spotify", "Spotify"),
            ("Amazon", "Amazon"),
            ("Jira", "Jira"),
            ("Confluence", "Confluence"),
            ("Trello", "Trello"),
            ("Canva", "Canva")
        ]
        for keyword, site_label in common_sites:
            if keyword.lower() in clean_tab.lower():
                site = site_label
                break

        if not clean_tab:
            clean_tab = "New Tab"

        return {
            "detail_type": "tab",
            "detail_name": clean_tab,
            "site_or_project": site or browser_name
        }

    # 5. Visual Studio Code
    if "code" in app:
        # e.g., "● database.py - App Tracker - Visual Studio Code"
        clean = raw.replace("● ", "").replace("- Visual Studio Code", "").strip()
        parts = clean.split(" - ")
        if len(parts) >= 2:
            return {
                "detail_type": "file",
                "detail_name": parts[0].strip(),
                "site_or_project": parts[1].strip()
            }
        return {
            "detail_type": "file",
            "detail_name": clean or "Workspace",
            "site_or_project": "VS Code"
        }

    # 6. Visual Studio (devenv.exe)
    if "devenv" in app:
        clean = raw.replace("- Microsoft Visual Studio", "").strip()
        return {
            "detail_type": "file",
            "detail_name": clean or "Solution",
            "site_or_project": "Visual Studio"
        }

    # 7. JetBrains IDEs (PyCharm, IntelliJ, WebStorm, CLion, etc.)
    if any(jb in app for jb in ["pycharm", "idea", "webstorm", "clion", "rider", "goland"]):
        parts = raw.split(" – ")
        if len(parts) >= 2:
            return {
                "detail_type": "file",
                "detail_name": parts[0].strip(),
                "site_or_project": parts[1].strip()
            }
        return {
            "detail_type": "file",
            "detail_name": raw,
            "site_or_project": "IDE"
        }

    # 8. PDF Readers (Acrobat, Sumatra, Foxit)
    if any(p in app for p in ["acrobat", "acroprd", "sumatra", "foxit", "pdf"]):
        m = re.match(r"^(.*?\.pdf)", raw, re.IGNORECASE)
        pdf_name = m.group(1).strip() if m else raw
        return {
            "detail_type": "file",
            "detail_name": pdf_name,
            "site_or_project": "PDF Document"
        }

    # 9. Terminal / PowerShell / Command Prompt
    if any(t in app for t in ["terminal", "cmd", "powershell", "pwsh", "bash"]):
        return {
            "detail_type": "window",
            "detail_name": raw or "Terminal",
            "site_or_project": "CLI / Terminal"
        }

    # 10. File Explorer
    if "explorer" in app:
        folder = raw if raw and raw != "File Explorer" else "This PC"
        return {
            "detail_type": "file",
            "detail_name": folder,
            "site_or_project": "File Explorer"
        }

    # Fallback / Default
    return {
        "detail_type": "window",
        "detail_name": raw or app_name,
        "site_or_project": app_name.replace(".exe", "").capitalize()
    }

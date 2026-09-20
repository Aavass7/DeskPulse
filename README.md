# DeskPulse ⏱⚡
> **Ultra-Lightweight Desktop Activity & Productivity Tracker for Windows**  
> Consumes only **~20 MB RAM**, virtually 0% CPU, and minimal disk space.

---

## 🌟 Key Highlights

- **Ultra-Low Memory Footprint**: Uses only **~20–22 MB RAM** (unlike Electron apps like RescueTime which consume 200MB–400MB+).
- **Tracks Your Whole Day**: Accurately logs the exact start time, end time, duration, application name, and active window title.
- **Productivity Scoring**: Evaluates your day into **Productive**, **Neutral**, and **Distracting** segments, computing a live **0–100% Productivity Pulse**.
- **Smart Idle / AFK Detection**: Detects when you are away from your keyboard and mouse (default 3 minutes) via native Windows Win32 `GetLastInputInfo`, preventing false work time.
- **On-Demand Web Dashboard**: Beautiful, dark-mode analytics dashboard served locally at `http://127.0.0.1:8765`. Close the tab anytime without affecting tracking.
- **System Tray Integration**: Sits quietly in your Windows notification area. Right-click to Pause, Resume, Open Dashboard, or Exit.
- **100% Local & Private**: All data is saved in a local SQLite database (`deskpulse.db`). Nothing leaves your machine.

---

## 🚀 Quick Start

### 1. Launch with Console / Tray
Double-click `start.bat` or run:
```bash
python main.py
```
This starts the tracker, opens the dashboard in your default browser, and docks into your Windows System Tray.

### 2. Launch Silently in Background (Zero Windows)
Double-click `run_silent.vbs` or run:
```bash
wscript.exe run_silent.vbs
```
This runs DeskPulse completely hidden in the background, only visible in the Windows system tray.

### 3. Run Automatically on Windows Startup
- **Enable**: Double-click `enable_autostart.bat`. DeskPulse will automatically launch in the background whenever you log in or turn on your PC.
- **Disable**: Double-click `disable_autostart.bat` anytime to remove DeskPulse from Windows startup.

---

## 📊 Features & How It Works

### 1. "From What Time to How Long" Activity Log & File/Tab Details
The dashboard provides a detailed chronological table:
- **Time Range**: e.g., `09:15:20 → 10:30:45`
- **Duration**: e.g., `1h 15m 25s`
- **Application**: e.g., `excel.exe`, `chrome.exe`, `code.exe`
- **Granular File / Tab Detail**:
  - **Excel (`excel.exe`)**: Identifies the exact open workbook, e.g. `📁 Q3_Financial_Model.xlsx` or `📁 Budget_2026.xlsx`.
  - **Chrome / Edge / Firefox**: Isolates the exact active browser tab, e.g. `📑 Pull Requests · GitHub` or `📑 Python AI Tutorial - YouTube` (with website tag).
  - **VS Code (`code.exe`)**: Isolates the active file and workspace, e.g. `💻 service.py (App Tracker)`.
  - **Word / PowerPoint / PDF**: Isolates document names, e.g. `📁 Project_Spec.docx`.
- **Category Badge**: Productive (Green), Neutral (Gray), Distracting (Red), Away (Amber).

### 2. Expandable App Drilldowns in Dashboard
In the **Top Applications** panel:
- Click on any application (such as `chrome.exe` or `excel.exe`) to expand an instant nested breakdown showing every file or tab opened in that software, along with exact time spent on each item!

### 3. Productivity Scoring Engine
- Pre-configured smart rules for:
  - **Productive**: VS Code, Visual Studio, PyCharm, Cursor, Terminal/PowerShell, Figma, Obsidian, Office (Word/Excel), GitHub/GitLab, etc.
  - **Distracting**: YouTube, Netflix, Steam, Reddit, Twitter/X, TikTok, Games.
  - **Neutral**: File Explorer, Settings, Task Manager, Bitwarden.
- **High-Fidelity Browser Title Matching**: Watching a programming tutorial on YouTube vs. reading GitHub docs in Chrome will categorize each tab appropriately.
- **Custom Rules**: Click **"⚙ Rules"** in the top bar to add or customize rules. You can also re-score all past historical entries with 1 click!

### 4. Day Overview Visual Strip & Hourly Heatmap
- Continuous 24-hour Gantt-style strip displaying your entire day at a glance.
- 24-column hourly focus distribution showing which hours of the day you were most focused.

### 5. Automatic Computer-Wise & Multi-Device Tracking
- **Zero-Config Machine Identity**: Automatically identifies the computer hostname (e.g. `WORK-PC`, `HOME-LAPTOP`) and user without any manual setup.
- **Multi-Device Isolation**: If running across different machines or synced folders (e.g., OneDrive), each PC logs and extends its own sessions independently with zero collision.
- **Device Filter Selector**: View productivity analytics across **All Computers (Combined)** or filter by a specific machine using the device selector in the top navbar.

---

## 🛠 Command Line Options

```bash
python main.py --help

Options:
  --port PORT       Port for local dashboard (default: 8765)
  --no-browser      Do not automatically open browser on startup
  --headless        Run in pure console mode without system tray icon
```

---

## 🧪 Testing

Run the automated test suite:
```bash
python -m unittest tests/test_tracker.py
```
All tests verify Win32 hooks, database storage, classifier accuracy, and dashboard REST endpoints.

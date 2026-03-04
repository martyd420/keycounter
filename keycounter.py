 
import sys
import json
import os
import datetime
import threading
from pathlib import Path
from pynput import keyboard
from PyQt6.QtWidgets import QApplication, QSystemTrayIcon, QMenu
from PyQt6.QtGui import QIcon, QAction, QPixmap, QPainter, QColor, QFont
from PyQt6.QtCore import QTimer, Qt

if sys.platform == "win32":
    APP_DIR = Path(os.getenv("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "KeyCounter"
elif sys.platform == "darwin":
    APP_DIR = Path.home() / "Library" / "Application Support" / "KeyCounter"
else:
    APP_DIR = Path.home() / ".local" / "share" / "keycounter"

STATS_FILE = APP_DIR / "stats.json"
TEMP_STATS_FILE = APP_DIR / "stats.json.tmp"
APP_DIR.mkdir(parents=True, exist_ok=True)

def format_count(count):
    if count < 1_000:
        return str(count)
    elif count < 10_000:
        return f"{count/1_000:.1f}k"
    elif count < 1_000_000:
        return f"{int(count/1_000)}k"
    else:
        return f"{count/1_000_000:.1f}m"

class Counter:
    def __init__(self):
        self.lock = threading.Lock()
        self.total = {"keys": 0, "words": 0}
        self.daily = {}
        self.weekly = {}
        self.monthly = {}
        self.in_word = False
        self.is_dirty = False
        self.load()

    def load(self):
        if STATS_FILE.exists():
            try:
                with open(STATS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if not isinstance(data, dict):
                        data = {}

                    self.total = data.get("total", {"keys": 0, "words": 0})
                    self.daily = data.get("daily", {})
                    self.weekly = data.get("weekly", {})
                    self.monthly = data.get("monthly", {})
            except (json.JSONDecodeError, Exception) as e:
                print(f"Error: file damaged,  {e}")

    def save(self):
        with self.lock:
            if not self.is_dirty:
                return

            try:
                self.daily = dict(sorted(self.daily.items())[-365:])
                self.weekly = dict(sorted(self.weekly.items())[-52:])
                self.monthly = dict(sorted(self.monthly.items())[-12:])

                with open(TEMP_STATS_FILE, "w", encoding="utf-8") as f:
                    json.dump({
                        "total": self.total,
                        "daily": self.daily,
                        "weekly": self.weekly,
                        "monthly": self.monthly
                    }, f)

                TEMP_STATS_FILE.replace(STATS_FILE)
                self.is_dirty = False
            except Exception as e:
                print(f"Error: {e}")

    def get_period_keys(self):
        now = datetime.datetime.now()
        day_key = now.strftime("%Y-%m-%d")
        week_key = now.strftime("%G-%V")
        month_key = now.strftime("%Y-%m")
        return day_key, week_key, month_key

    def on_press(self, key):
        day_k, week_k, month_k = self.get_period_keys()

        char = getattr(key, 'char', None)
        is_word_char = bool(char and char.isalnum())

        with self.lock:
            self.total["keys"] += 1
            self.is_dirty = True

            periods = (
                (self.daily, day_k),
                (self.weekly, week_k),
                (self.monthly, month_k)
            )

            for period, key_val in periods:
                if key_val not in period:
                    period[key_val] = {"keys": 0, "words": 0}
                period[key_val]["keys"] += 1

            if is_word_char:
                if not self.in_word:
                    self.total["words"] += 1
                    for period, key_val in periods:
                        period[key_val]["words"] += 1
                    self.in_word = True
            else:
                self.in_word = False

    def get_current_stats(self):
        with self.lock:
            day_k, week_k, month_k = self.get_period_keys()
            return {
                "day": self.daily.get(day_k, {"keys": 0, "words": 0}).copy(),
                "week": self.weekly.get(week_k, {"keys": 0, "words": 0}).copy(),
                "month": self.monthly.get(month_k, {"keys": 0, "words": 0}).copy(),
                "total": self.total.copy()
            }

def create_count_icon(count):
    size = 32
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    text = format_count(count)

    font_size = 18 if len(text) <= 2 else (15 if len(text) == 3 else 12)
    font = QFont()
    font.setPixelSize(font_size)
    font.setBold(True)
    painter.setFont(font)

    painter.setPen(QColor(0, 0, 0))
    for dx in [-1, 1]:
        for dy in [-1, 1]:
            painter.drawText(pixmap.rect().adjusted(dx, dy, dx, dy), Qt.AlignmentFlag.AlignCenter, text)

    painter.setPen(QColor(255, 255, 255))
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, text)
    painter.end()

    return QIcon(pixmap)

class KeyCounterApp:
    def __init__(self):
        self.counter = Counter()
        self.app = QApplication(sys.argv)
        self.app.setQuitOnLastWindowClosed(False)
        self.last_displayed_count = -1

        self.tray_icon = QSystemTrayIcon()
        self.menu = QMenu()

        self.title_action = QAction("Keyboard Statistics")
        self.title_action.setEnabled(False)
        self.menu.addAction(self.title_action)
        self.menu.addSeparator()

        self.day_action = QAction("Today: 0 | 0"); self.day_action.setEnabled(False)
        self.week_action = QAction("Week: 0 | 0"); self.week_action.setEnabled(False)
        self.month_action = QAction("Month: 0 | 0"); self.month_action.setEnabled(False)
        self.total_action = QAction("Total: 0 | 0"); self.total_action.setEnabled(False)

        for action in [self.day_action, self.week_action, self.month_action, self.total_action]:
            self.menu.addAction(action)

        self.menu.addSeparator()

        self.reset_action = QAction("Reset All Statistics")
        self.reset_action.triggered.connect(self.reset_stats)
        self.menu.addAction(self.reset_action)

        self.quit_action = QAction("Quit")
        self.quit_action.triggered.connect(self.quit_app)
        self.menu.addAction(self.quit_action)

        self.tray_icon.setContextMenu(self.menu)

        self.ui_timer = QTimer()
        self.ui_timer.timeout.connect(self.update_ui)
        self.ui_timer.start(2000)

        self.save_timer = QTimer()
        self.save_timer.timeout.connect(self.counter.save)
        self.save_timer.start(60000)

        self.listener = keyboard.Listener(on_press=self.counter.on_press)
        self.listener.start()

        self.update_ui()
        self.tray_icon.show()

    def update_ui(self):
        stats = self.counter.get_current_stats()

        def fmt(s): return f"{format_count(s['keys'])} keys | {format_count(s['words'])} words"

        self.day_action.setText(f"Today: {fmt(stats['day'])}")
        self.week_action.setText(f"Week: {fmt(stats['week'])}")
        self.month_action.setText(f"Month: {fmt(stats['month'])}")
        self.total_action.setText(f"Total: {fmt(stats['total'])}")

        tooltip = (f"Today: {fmt(stats['day'])}\n"
                   f"Week: {fmt(stats['week'])}\n"
                   f"Month: {fmt(stats['month'])}\n"
                   f"Total: {fmt(stats['total'])}")
        self.tray_icon.setToolTip(tooltip)

        current_day_keys = stats['day']['keys']
        if current_day_keys != self.last_displayed_count:
            self.tray_icon.setIcon(create_count_icon(current_day_keys))
            self.last_displayed_count = current_day_keys

    def reset_stats(self):
        with self.counter.lock:
            self.counter.total = {"keys": 0, "words": 0}
            self.counter.daily = {}
            self.counter.weekly = {}
            self.counter.monthly = {}
            self.counter.is_dirty = True
        self.counter.save()
        self.update_ui()

    def quit_app(self):
        self.listener.stop()
        self.counter.save()
        self.app.quit()

    def run(self):
        sys.exit(self.app.exec())

if __name__ == "__main__":
    app = KeyCounterApp()
    app.run()

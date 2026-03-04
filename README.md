# KeyCounter

A lightweight Python application that tracks keystrokes and word counts, displaying real-time statistics in the system tray.

## Features

- **Keystroke & Word Tracking:** Monitors activity across the entire system.
- **Period Statistics:** Tracks daily, weekly, monthly, and total counts.
- **Tray Integration:** Shows the current daily keystroke count directly in the system tray icon.
- **Persistent Storage:** Statistics are automatically saved to a local JSON file.
- **Cross-Platform:** Supports Windows, macOS, and Linux.

## Requirements

- Python 3.8+
- PyQt6
- pynput

## Installation

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Run the application:
   ```bash
   python keycounter.py
   ```

## Statistics Location

Data is stored in the following directories depending on your OS:
- **Windows:** `%LOCALAPPDATA%/KeyCounter/stats.json`
- **macOS:** `~/Library/Application Support/KeyCounter/stats.json`
- **Linux:** `~/.local/share/keycounter/stats.json`

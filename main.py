"""
main.py — AirShare entry point.

Assembles the app by combining all Mixin classes into a single
GestureFileTransfer class, then launches the Tkinter main loop.

Run:
    python main.py          # instance 1  (port 5555)
    python main.py 2        # instance 2  (port 5556)  — for local testing
"""

# ── Suppress noisy library logs before anything else imports them ─────────────
import os
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
os.environ['OPENCV_VIDEOIO_DEBUG']  = '0'
os.environ['GLOG_minloglevel']      = '3'

import sys

def resource_path(relative: str) -> str:
    """Return correct absolute path — works both as .py script and frozen .exe."""
    if getattr(sys, 'frozen', False):
        base = sys._MEIPASS          # PyInstaller temp folder
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, relative)

import logging
logging.getLogger('mediapipe').setLevel(logging.ERROR)

import sys
import socket
import time
from collections import deque

import customtkinter as ctk
import mediapipe as mp
import pyautogui

from config import (
    BASE_PORT, BROADCAST_PORT, BT_UUID,
    ACTION_COOLDOWN, SCROLL_COOLDOWN,
    MOUSE_FRAME_MARGIN, MOUSE_SMOOTHENING,
    HEARTBEAT_INTERVAL, HEARTBEAT_TIMEOUT,
    MP_DETECTION_CONF, MP_TRACKING_CONF,
    HAS_BLUETOOTH,
)
from theme      import get_palette
from audio      import AudioFeedback
from network    import NetworkMixin
from gestures   import GestureMixin
from ui.screens   import ScreensMixin
from ui.dashboard import DashboardMixin

# Silence pyautogui failsafe (gesture mouse can naturally reach corners)
pyautogui.FAILSAFE = False
ctk.set_appearance_mode("Dark")


class GestureFileTransfer(
    NetworkMixin,
    GestureMixin,
    ScreensMixin,
    DashboardMixin,
    ctk.CTk,
):
    """
    Main application class.  Inherits all functionality from Mixin classes:
      NetworkMixin   — TCP/UDP networking, file transfer, heartbeat
      GestureMixin   — camera, MediaPipe, gesture detection + handlers
      ScreensMixin   — mode selection and discovery screens
      DashboardMixin — dashboard UI, tick loop, log, queue, history, browse
    """

    def __init__(self):
        ctk.CTk.__init__(self)

        self.instance = int(sys.argv[1]) if len(sys.argv) > 1 else 1
        self.configure(fg_color="#080C10")

        # ── Audio & MediaPipe ──────────────────────────────────────
        self.audio    = AudioFeedback()
        self.audio.speak("System Initialized")
        self.mp_hands = mp.solutions.hands
        self.hands    = self.mp_hands.Hands(
            static_image_mode=False, max_num_hands=1,
            min_detection_confidence=MP_DETECTION_CONF,
            min_tracking_confidence=MP_TRACKING_CONF,
        )
        self.mp_draw = mp.solutions.drawing_utils

        # ── Networking ────────────────────────────────────────────
        self.PORT            = BASE_PORT + (self.instance - 1)
        self.BROADCAST_PORT  = BROADCAST_PORT
        self.BT_UUID         = BT_UUID
        self.device_name     = f"{socket.gethostname()}_{self.instance}"
        self.connection_mode = "WIFI"
        self.devices         = {}
        self.connected_device_info = None
        self.is_connected    = False

        # ── App state ─────────────────────────────────────────────
        self.selected_file    = None
        self.is_grabbing      = False
        self.was_grabbing     = False
        self.prev_hand_y      = 0
        self.is_browsing      = False
        self.remote_has_file  = False
        self.last_action_time = 0
        self.action_cooldown  = ACTION_COOLDOWN
        self.scroll_cooldown  = SCROLL_COOLDOWN

        # ── Heartbeat ─────────────────────────────────────────────
        self._heartbeat_active  = False
        self._missed_heartbeats = 0
        self.HEARTBEAT_INTERVAL = HEARTBEAT_INTERVAL
        self.HEARTBEAT_TIMEOUT  = HEARTBEAT_TIMEOUT

        # ── Transfer ──────────────────────────────────────────────
        self._cancel_transfer    = False
        self._transfer_progress  = 0
        self._history_file = os.path.join(
            os.path.expanduser("~"), "Downloads", "airshare_history.json"
        )
        self.transfer_history = self._load_history()

        # ── Dashboard live data ───────────────────────────────────
        self.activity_log         = []
        self.transfer_queue_items = []
        self.gesture_count        = 0
        self.session_start        = time.time()
        self.current_fps          = 60
        self.confidence           = 0
        self.latency_ms           = 0
        self.frame_times          = deque(maxlen=30)
        self.confidence_history   = deque(maxlen=60)

        # ── Mouse control ─────────────────────────────────────────
        self.wScr, self.hScr = pyautogui.size()
        self.frameR          = MOUSE_FRAME_MARGIN
        self.smoothening     = MOUSE_SMOOTHENING
        self.plocX = self.plocY = 0
        self.clocX = self.clocY = 0
        self.prevScrollY     = 0

        # ── UI ────────────────────────────────────────────────────
        self.title(f"AirShare — {self.device_name}")
        self.geometry("1440x820")
        self.gesture_cards    = {}
        self._gif_frames_cache = None

        # ── Theme ─────────────────────────────────────────────────
        self.theme = "dark"
        ctk.set_appearance_mode("Dark")

        # ── Servers & Discovery ───────────────────────────────────
        self._broadcast_active = False
        self.start_wifi_server()
        if HAS_BLUETOOTH:
            self.start_bluetooth_server()
        self.start_wifi_discovery_listener()

        self.show_mode_selection_screen()

    # ── Shared helpers ────────────────────────────────────────────

    def clear_window(self):
        for widget in self.winfo_children():
            widget.destroy()

    def T(self) -> dict:
        """Return the current theme's color palette dict."""
        return get_palette(getattr(self, 'theme', 'dark'))

    def toggle_theme(self):
        self.theme = "light" if self.theme == "dark" else "dark"
        ctk.set_appearance_mode("Light" if self.theme == "light" else "Dark")
        if self.is_connected:
            self.show_dashboard_screen()
        elif hasattr(self, 'scroll_frame') and self.scroll_frame.winfo_exists():
            self.show_discovery_screen()
        else:
            self.show_mode_selection_screen()

    def run(self):
        self.mainloop()


if __name__ == "__main__":
    app = GestureFileTransfer()
    app.run()

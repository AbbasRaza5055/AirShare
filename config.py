"""
config.py — Project-wide constants for AirShare.
Edit this file to change icon paths, ports, or tuning parameters.
"""

import os

# ── Icon paths ────────────────────────────────────────────────────────────────
# Update these to wherever your PNG assets live
_BASE = os.path.dirname(os.path.abspath(__file__))
WIFI_ICON_PATH = os.path.join(_BASE, "assets", "wifi-solid.png")
BT_ICON_PATH   = os.path.join(_BASE, "assets", "bluetooth-brands-solid.png")
GIF_PATH       = os.path.join(_BASE, "assets", "mouse_tutorial.gif")

# ── Network ───────────────────────────────────────────────────────────────────
BASE_PORT      = 5555   # instance 1 → 5555, instance 2 → 5556, etc.
BROADCAST_PORT = 5550
BT_UUID        = "94f39d29-7d6d-437d-973b-fba39e49d4ee"
BT_CHANNEL     = 4

# ── Gesture tuning ────────────────────────────────────────────────────────────
ACTION_COOLDOWN     = 1.0   # seconds between gesture triggers
SCROLL_COOLDOWN     = 0.5
MOUSE_FRAME_MARGIN  = 100   # px border excluded from cursor mapping
MOUSE_SMOOTHENING   = 7

# ── Heartbeat ─────────────────────────────────────────────────────────────────
HEARTBEAT_INTERVAL  = 5     # seconds between pings
HEARTBEAT_TIMEOUT   = 3     # missed pings before reconnect

# ── MediaPipe ─────────────────────────────────────────────────────────────────
MP_DETECTION_CONF   = 0.7
MP_TRACKING_CONF    = 0.5

# ── Bluetooth ─────────────────────────────────────────────────────────────────
try:
    import bluetooth
    HAS_BLUETOOTH = True
except ImportError:
    HAS_BLUETOOTH = False

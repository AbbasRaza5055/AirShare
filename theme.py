"""
theme.py — Color palettes and shared UI utilities for AirShare.
"""


DARK_PALETTE = {
    "BG":       "#080c10",
    "SIDE_BG":  "#0D1318",
    "CARD_BG":  "#111820",
    "BORDER":   "#1A2A35",
    "TEXT_HI":  "#E2E8F0",
    "TEXT_MID": "#64748B",
    "TEXT_DIM": "#94A3B8",
    "ACCENT_G": "#00D296",
    "ACCENT_B": "#3B82F6",
    "ACCENT_O": "#F59E0B",
    "ACCENT_R": "#EF4444",
    "dot_dim":  "#1A4030",
}

LIGHT_PALETTE = {
    "BG":       "#F5F3FF",
    "SIDE_BG":  "#EDE9FE",
    "CARD_BG":  "#FFFFFF",
    "BORDER":   "#C4B5FD",
    "TEXT_HI":  "#1E1B4B",
    "TEXT_MID": "#5B21B6",
    "TEXT_DIM": "#7C3AED",
    "ACCENT_G": "#059669",
    "ACCENT_B": "#4F46E5",
    "ACCENT_O": "#D97706",
    "ACCENT_R": "#DC2626",
    "dot_dim":  "#DDD6FE",
}


def get_palette(theme: str) -> dict:
    """Return the color palette dict for the given theme name ('dark' | 'light')."""
    return LIGHT_PALETTE if theme == "light" else DARK_PALETTE

#Utility function
def fmt_size(n: int) -> str:
    """Format byte count as a human-readable KB / MB string."""
    return f"{n / 1048576:.1f} MB" if n >= 1048576 else f"{n / 1024:.1f} KB"

"""
ui/screens.py — Mode Selection and Device Discovery screens for AirShare.
"""

import threading
import customtkinter as ctk
import numpy as np
from PIL import Image


class ScreensMixin:
    """
    Mixin added to GestureFileTransfer.
    Provides show_mode_selection_screen and show_discovery_screen.
    """

    # ==========================================
    # PHASE 0: MODE SELECTION
    # ==========================================

    def show_mode_selection_screen(self):
        self.clear_window()
        self.is_connected        = False
        self._cam_thread_running = False
        self.use_camera          = False
        self._broadcast_active   = False
        self.devices             = {}
        if hasattr(self, 'cap') and self.cap:
            self.cap.release()
            self.cap = None
        self._log_row_count = 0

        p = self.T()
        self.configure(fg_color=p["BG"])

        ctk.CTkButton(
            self,
            text="☀ Light" if self.theme == "dark" else "🌙 Dark",
            width=100, height=30, font=("Courier", 10, "bold"),
            fg_color=p["CARD_BG"], hover_color=p["BORDER"],
            text_color=p["ACCENT_G"], border_width=1, border_color=p["BORDER"],
            corner_radius=6, command=self.toggle_theme
        ).place(relx=1.0, rely=0.0, anchor="ne", x=-16, y=12)

        container = ctk.CTkFrame(
            self, fg_color=p["SIDE_BG"], corner_radius=20,
            border_width=1, border_color=p["ACCENT_G"]
        )
        container.place(relx=0.5, rely=0.5, anchor="center")

        ctk.CTkLabel(container, text="DEVICE SETUP",
                     font=("Space Mono", 30, "bold"),
                     text_color=p["ACCENT_G"]).pack(pady=(30, 8))
        ctk.CTkLabel(container, text="Select Connection Mode",
                     font=("Arial", 30, "bold"),
                     text_color=p["TEXT_HI"]).pack(pady=(0, 6))
        ctk.CTkLabel(container,
                     text="Choose how your device connects to the network",
                     font=("Arial", 13),
                     text_color=p["TEXT_MID"]).pack(pady=(0, 30))

        btn_frame = ctk.CTkFrame(container, fg_color="transparent")
        btn_frame.pack(padx=30, pady=(0, 30))

        wifi_hover = "#E0E7FF" if self.theme == "light" else "#0E2A35"
        bt_hover   = "#EDE9FE" if self.theme == "light" else "#1A0A2E"

        try:
            from config import WIFI_ICON_PATH, BT_ICON_PATH
        except ImportError:
            WIFI_ICON_PATH = r"assets\wifi-solid.png"
            BT_ICON_PATH   = r"assets\bluetooth-brands-solid.png"

        self._make_mode_card(
            btn_frame, icon=WIFI_ICON_PATH, title="Wi-Fi",
            desc="High-speed wireless\ninternet connection",
            border_color=p["ACCENT_B"], hover_bg=wifi_hover,
            command=lambda: self.set_mode("WIFI")
        ).pack(side="left", padx=15)

        from config import HAS_BLUETOOTH
        self._make_mode_card(
            btn_frame, icon=BT_ICON_PATH, title="Bluetooth",
            desc="Short-range wireless\ndevice pairing",
            border_color="#A855F7", hover_bg=bt_hover,
            command=lambda: self.set_mode("BLUETOOTH"),
            disabled=(not HAS_BLUETOOTH)
        ).pack(side="left", padx=15)

    def _make_mode_card(self, parent, icon, title, desc,
                        border_color, hover_bg, command, disabled=False):
        p          = self.T()
        alpha_bg   = p["SIDE_BG"]  if not disabled else p["CARD_BG"]
        text_alpha = p["TEXT_HI"]  if not disabled else p["BORDER"]
        desc_alpha = p["TEXT_MID"] if not disabled else p["BORDER"]
        border     = border_color  if not disabled else p["BORDER"]

        card = ctk.CTkFrame(
            parent, width=220, height=230, corner_radius=20,
            fg_color=alpha_bg, border_width=2, border_color=border
        )
        card.pack_propagate(False)

        icon_lbl_kwargs = dict(fg_color="transparent")
        _fallback = "📶" if "Wi" in title else "🦷"
        _loaded   = False
        try:
            import os
            if os.path.isfile(icon):
                _img = Image.open(icon).convert("RGBA")
                arr  = np.array(_img, dtype=float)
                hx   = border_color.lstrip("#")
                rv, gv, bv = int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)
                ac = arr[:, :, 3:4] / 255.0
                arr[:, :, 0] = rv * ac[:, :, 0]
                arr[:, :, 1] = gv * ac[:, :, 0]
                arr[:, :, 2] = bv * ac[:, :, 0]
                tinted  = Image.fromarray(arr.astype("uint8"))
                ctk_img = ctk.CTkImage(light_image=tinted, dark_image=tinted, size=(48, 48))
                icon_lbl_kwargs.update(image=ctk_img, text="")
                _loaded = True
        except Exception as e:
            print(f"[icon error] {icon}: {e}")

        if not _loaded:
            icon_lbl_kwargs.update(text=_fallback, font=("Segoe UI Emoji", 45),
                                   text_color=border_color)

        ctk.CTkLabel(card, **icon_lbl_kwargs).pack(pady=(32, 8))
        ctk.CTkLabel(card, text=title, font=("Arial", 15, "bold"),
                     text_color=text_alpha).pack()
        ctk.CTkLabel(card, text=desc, font=("Arial", 11),
                     text_color=desc_alpha, justify="center").pack(pady=(5, 0))

        if not disabled:
            def on_enter(e): card.configure(fg_color=hover_bg, border_color=border_color)
            def on_leave(e): card.configure(fg_color=alpha_bg,  border_color=border_color)
            def on_click(e): command()
            for w in [card] + card.winfo_children():
                w.bind("<Enter>",    on_enter)
                w.bind("<Leave>",    on_leave)
                w.bind("<Button-1>", on_click)
        return card

    def set_mode(self, mode: str):
        self.connection_mode   = mode
        self.devices           = {}
        self.audio.speak(f"{mode} Mode Selected")
        self._broadcast_active = False
        import time; time.sleep(0.05)
        self._broadcast_active = True
        self.start_wifi_discovery_broadcast()
        self.show_discovery_screen()

    # ==========================================
    # PHASE 1: DEVICE DISCOVERY
    # ==========================================

    def show_discovery_screen(self):
        self.clear_window()
        self.devices = {}
        p = self.T()
        self.configure(fg_color=p["BG"])

        ctk.CTkButton(
            self,
            text="☀ Light" if self.theme == "dark" else "🌙 Dark",
            width=100, height=30, font=("Courier", 10, "bold"),
            fg_color=p["CARD_BG"], hover_color=p["BORDER"],
            text_color=p["ACCENT_G"], border_width=1, border_color=p["BORDER"],
            corner_radius=6, command=self.toggle_theme
        ).place(relx=1.0, rely=0.0, anchor="ne", x=-16, y=12)

        container = ctk.CTkFrame(
            self, corner_radius=20, fg_color=p["SIDE_BG"],
            border_width=1, border_color=p["ACCENT_G"]
        )
        container.place(relx=0.5, rely=0.5, anchor="center",
                        relwidth=0.60, relheight=0.82)

        header_frame = ctk.CTkFrame(container, fg_color="transparent")
        header_frame.pack(fill="x", padx=24, pady=(20, 0))

        ctk.CTkButton(
            header_frame, text="← Back", command=self.show_mode_selection_screen,
            width=90, height=34, font=("Space Mono", 15, "bold"),
            fg_color=p["SIDE_BG"], hover_color=p["ACCENT_G"],
            text_color=p["TEXT_HI"], border_width=1,
            border_color=p["ACCENT_G"], corner_radius=8
        ).pack(side="left")

        badge_color = p["ACCENT_B"] if self.connection_mode == "WIFI" else "#A855F7"
        ctk.CTkLabel(header_frame, text=f"  {self.connection_mode}  ",
                     font=("Space Mono", 15, "bold"),
                     text_color=badge_color, fg_color=p["SIDE_BG"],
                     corner_radius=6).pack(side="right")

        ctk.CTkLabel(container, text="Scanning for Devices",
                     font=("Arial", 26, "bold"),
                     text_color=p["TEXT_HI"]).pack(pady=(18, 4))

        self.net_info_lbl = ctk.CTkLabel(container, text="",
                                          font=("Arial", 12),
                                          text_color=p["TEXT_MID"])
        self.net_info_lbl.pack(pady=(0, 16))
        self.update_network_info_label()

        ctk.CTkFrame(container, height=1, fg_color=p["ACCENT_B"]).pack(
            fill="x", padx=24, pady=(0, 12))

        devices_header = ctk.CTkFrame(container, fg_color="transparent")
        devices_header.pack(fill="x", padx=24, pady=(0, 8))
        ctk.CTkLabel(devices_header, text="AVAILABLE DEVICES",
                     font=("Space Mono", 15, "bold"),
                     text_color=p["ACCENT_G"]).pack(side="left")

        self.scan_dot_lbl = ctk.CTkLabel(devices_header, text="● scanning",
                                          font=("Arial", 13), text_color=badge_color)
        self.scan_dot_lbl.pack(side="right")
        self._animate_scan_dot(badge_color)

        self.scroll_frame = ctk.CTkScrollableFrame(
            container, fg_color=p["BG"],
            scrollbar_button_color=p["BORDER"],
            scrollbar_button_hover_color=p["ACCENT_B"],
            corner_radius=12
        )
        self.scroll_frame.pack(fill="both", expand=True, padx=24, pady=(0, 16))

        ctk.CTkButton(
            container, text="Refresh Scan", command=self.refresh_list,
            height=44, font=("Space Mono", 15, "bold"),
            fg_color=badge_color,
            hover_color="#2563EB" if self.connection_mode == "WIFI" else "#7C3AED",
            text_color="#FFFFFF", corner_radius=12
        ).pack(fill="x", padx=24, pady=(0, 20))

        self.refresh_list()
        self.update_connection_list()

    def _animate_scan_dot(self, color, state=True):
        if not hasattr(self, 'scan_dot_lbl') or not self.scan_dot_lbl.winfo_exists():
            return
        self.scan_dot_lbl.configure(text_color=color if state else "#1A3040")
        self.after(600, lambda: self._animate_scan_dot(color, not state))

    def update_network_info_label(self):
        if self.connection_mode == "WIFI":
            txt = f"My IP: {self.get_local_ip()} | Port: {self.PORT}"
        else:
            txt = "Bluetooth: Discoverable"
        self.net_info_lbl.configure(text=txt)

    def refresh_list(self):
        from config import HAS_BLUETOOTH
        if self.connection_mode == "BLUETOOTH" and HAS_BLUETOOTH:
            import bluetooth
            for widget in self.scroll_frame.winfo_children():
                widget.destroy()
            ctk.CTkLabel(self.scroll_frame, text="Scanning Bluetooth...",
                         text_color="#F59E0B").pack(pady=10)
            self.audio.speak("Scanning for devices")
            self.update()
            threading.Thread(target=self.scan_bluetooth, daemon=True).start()
        else:
            self.devices = {}

    def scan_bluetooth(self):
        try:
            import bluetooth
            nearby_devices = bluetooth.discover_devices(lookup_names=True)
            self.devices   = {}
            for addr, name in nearby_devices:
                self.devices[name] = {'addr': addr, 'channel': 4}
            self.after(0, self.update_connection_list)
        except Exception as e:
            print(f"BT Scan Error: {e}")

    def update_connection_list(self):
        if not hasattr(self, 'scroll_frame') or not self.scroll_frame.winfo_exists():
            return
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()
        names = sorted(self.devices.keys())

        p           = self.T()
        badge_color = p["ACCENT_B"] if self.connection_mode == "WIFI" else "#A855F7"

        if not names:
            empty_frame = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
            empty_frame.pack(expand=True, fill="both", pady=40)
            ctk.CTkLabel(empty_frame, text="No devices found nearby",
                         font=("Arial", 13), text_color=p["ACCENT_G"]).pack()
            ctk.CTkLabel(empty_frame,
                         text="Make sure the other device is running the app",
                         font=("Space Mono", 11),
                         text_color=p["TEXT_MID"]).pack(pady=(4, 0))

        for name in names:
            row = ctk.CTkFrame(self.scroll_frame, fg_color=p["SIDE_BG"],
                               corner_radius=10, border_width=1,
                               border_color=p["BORDER"])
            row.pack(fill="x", pady=5, padx=4)
            ctk.CTkLabel(row, text="💻  " + name,
                         font=("Arial", 16, "bold"),
                         text_color=p["TEXT_HI"], anchor="w").pack(
                             side="left", padx=16, pady=14)
            ctk.CTkButton(
                row, text="Connect →", width=110, height=32,
                font=("Space Mono", 14, "bold"),
                fg_color=badge_color,
                hover_color="#2563EB" if self.connection_mode == "WIFI" else "#7C3AED",
                text_color="#FFFFFF", corner_radius=8,
                command=lambda n=name: self.connect_to_specific_device(n)
            ).pack(side="right", padx=12, pady=10)

        if self.connection_mode == "WIFI":
            self.after(2000, self.update_connection_list)

    def connect_to_specific_device(self, target_name: str):
        import json, struct, threading
        dev = self.devices[target_name]
        if self.connection_mode == "WIFI":
            self.connected_device_info = {
                'type': 'WIFI', 'ip': dev['ip'], 'port': dev['port']
            }
        else:
            self.connected_device_info = {
                'type': 'BLUETOOTH', 'addr': dev['addr'], 'channel': dev['channel']
            }
        self.connected_device_name = target_name
        self.is_connected          = True
        self.audio.speak_urgent("Connected to partner")
        self._start_heartbeat()

        def _notify():
            try:
                s = self.get_socket()
                if s:
                    data = json.dumps({
                        "type":        "COMMAND",
                        "cmd":         "CONNECTION_REQUEST",
                        "sender":      self.device_name,
                        "sender_ip":   self.get_local_ip(),
                        "sender_port": self.PORT,
                    }).encode()
                    s.send(struct.pack('!I', len(data)))
                    s.send(data)
                    s.close()
            except Exception as e:
                print(f"[Auto-connect notify] {e}")
        threading.Thread(target=_notify, daemon=True).start()

        self.show_dashboard_screen()

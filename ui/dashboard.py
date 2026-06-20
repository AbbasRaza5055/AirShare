"""
ui/dashboard.py — Dashboard screen, live-update tick, activity log,
                   transfer queue, history window, and file browsing for AirShare.
"""

import os
import time
import threading
from datetime import datetime

import customtkinter as ctk
import tkinter as tk
from tkinter import filedialog, messagebox
from PIL import Image

from theme import fmt_size


class DashboardMixin:
    """
    Mixin added to GestureFileTransfer.
    Provides show_dashboard_screen and all dashboard-related helpers.
    """

    # ==========================================
    # SUCCESS ANIMATION
    # ==========================================

    def show_modern_success_toast(self, filename, action="Sent"):
        import customtkinter as ctk

        # 1. Create a sleek, borderless popup window
        toast = ctk.CTkToplevel(self)
        toast.overrideredirect(True)  # Removes OS window borders/title bar
        toast.attributes("-topmost", True)
        toast.attributes("-alpha", 0.0)  # Start completely transparent

        # 2. Size and centering logic
        w, h = 320, 140
        # Calculate center relative to the main application window
        x = self.winfo_x() + (self.winfo_width() // 2) - (w // 2)
        y = self.winfo_y() + (self.winfo_height() // 2) - (h // 2)
        toast.geometry(f"{w}x{h}+{x}+{y}")

        # 3. Styling the toast
        p = self.T()
        toast.configure(fg_color=p["CARD_BG"])
        
        # Inner border frame for a nice clean look
        border = ctk.CTkFrame(
            toast, 
            fg_color=p["CARD_BG"], 
            border_width=2, 
            border_color=p["ACCENT_G"], 
            corner_radius=12
        )
        border.pack(fill="both", expand=True, padx=2, pady=2)

        # 4. Content (Icon and Text)
        icon_lbl = ctk.CTkLabel(border, text="🎉", font=("Segoe UI Emoji", 36))
        icon_lbl.pack(pady=(15, 5))
        
        display_name = filename if len(filename) <= 22 else filename[:19] + "..."
        text_lbl = ctk.CTkLabel(
            border, 
            text=f"Successfully {action}!\n{display_name}", 
            font=("Space Mono", 14, "bold"), 
            text_color=p["TEXT_HI"]
        )
        text_lbl.pack(pady=(0, 15))

        # 5. Smooth Fade-In / Fade-Out Animation
        def fade_in(alpha=0.0):
            if alpha < 1.0:
                alpha += 0.08  # Increase opacity
                toast.attributes("-alpha", alpha)
                self.after(15, fade_in, alpha)
            else:
                self.after(2500, fade_out, 1.0)  # Wait 2.5 seconds, then fade out

        def fade_out(alpha=1.0):
            if alpha > 0.0:
                alpha -= 0.08  # Decrease opacity
                toast.attributes("-alpha", alpha)
                self.after(15, fade_out, alpha)
            else:
                toast.destroy()  # Clean up memory once invisible

        # Start the animation
        fade_in()

        
    # ==========================================
    # PHASE 2: DASHBOARD
    # ==========================================

    def show_dashboard_screen(self):
        self.clear_window()
        self.use_camera = True

        p       = self.T()
        BG      = p["BG"];      SIDE_BG = p["SIDE_BG"]; CARD_BG = p["CARD_BG"]
        BORDER  = p["BORDER"];  TEXT_HI = p["TEXT_HI"]; TEXT_MID= p["TEXT_MID"]
        TEXT_DIM= p["TEXT_DIM"]
        ACCENT_G= p["ACCENT_G"]; ACCENT_B= p["ACCENT_B"]
        ACCENT_O= p["ACCENT_O"]; ACCENT_R= p["ACCENT_R"]

        self.configure(fg_color=BG)

        # ── TOP BAR ──────────────────────────────────────────────────
        topbar = ctk.CTkFrame(self, fg_color=SIDE_BG, corner_radius=0,
                              border_width=0, height=52)
        topbar.pack(fill="x", side="top")
        topbar.pack_propagate(False)

        top_left = ctk.CTkFrame(topbar, fg_color="transparent")
        top_left.pack(side="left", padx=20, fill="y")

        dot_canvas = tk.Canvas(top_left, width=10, height=10, bg=SIDE_BG,
                               highlightthickness=0)
        dot_canvas.pack(side="left", padx=(0, 8), pady=21)
        dot_canvas.create_oval(1, 1, 9, 9, fill=ACCENT_G, outline="")
        self._pulse_dot(dot_canvas, ACCENT_G)

        ctk.CTkLabel(top_left, text="AIR SHARE", font=("Space Mono", 17, "bold"),
                     text_color=ACCENT_G).pack(side="left", padx=(0, 14), pady=16)
        ctk.CTkLabel(top_left, text="AI TRACKING ACTIVE",
                     font=("Space Mono", 14), text_color=ACCENT_G,
                     fg_color=CARD_BG, corner_radius=2).pack(side="left", ipady=3, ipadx=10)

        top_right = ctk.CTkFrame(topbar, fg_color="transparent")
        top_right.pack(side="right", padx=20, fill="y")

        conn_pill = ctk.CTkFrame(top_right, fg_color=CARD_BG,
                                  corner_radius=4, border_width=1, border_color=BORDER)
        conn_pill.pack(side="right", pady=10)
        ctk.CTkLabel(conn_pill, text="●", font=("Arial", 9),
                     text_color=ACCENT_G).pack(side="left", padx=(10, 4))
        ctk.CTkLabel(conn_pill, text=self.connected_device_name,
                     font=("Space Mono", 15),
                     text_color=TEXT_HI).pack(side="left", padx=(0, 12))

        ctk.CTkButton(
            top_right,
            text="☀" if self.theme == "dark" else "🌙",
            width=32, height=32, font=("Space Mono", 14),
            fg_color=CARD_BG, hover_color=BORDER,
            text_color=ACCENT_G, border_width=1, border_color=BORDER,
            corner_radius=4, command=self.toggle_theme
        ).pack(side="right", padx=(0, 8), pady=10)

        # ── MAIN BODY ─────────────────────────────────────────────────
        body = ctk.CTkFrame(self, fg_color=BG)
        body.pack(fill="both", expand=True)
        body.grid_columnconfigure(0, minsize=220, weight=0)
        body.grid_columnconfigure(1, weight=1, minsize=300)
        body.grid_columnconfigure(2, minsize=400, weight=0)
        body.grid_rowconfigure(0, weight=1)

        # ── LEFT SIDEBAR ──────────────────────────────────────────────
        left_col = ctk.CTkFrame(body, fg_color=SIDE_BG, corner_radius=0)
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 1))

        ctk.CTkFrame(left_col, fg_color=ACCENT_G, height=1).pack(fill="x")
        ctk.CTkLabel(left_col, text="GESTURE MAP",
                     font=("Space Mono", 15, "bold"),
                     text_color=ACCENT_G).pack(anchor="w", padx=60, pady=(18, 8))

        self.gesture_cards = {}

        def add_gesture_card(key, icon, title, desc, accent):
            outer = ctk.CTkFrame(left_col, fg_color=CARD_BG,
                                  border_width=1, border_color=BORDER, corner_radius=6)
            outer.pack(fill="x", padx=20, pady=5)
            inner = ctk.CTkFrame(outer, fg_color="transparent")
            inner.pack(side="left", fill="both", expand=True, padx=30, pady=12)
            top_row = ctk.CTkFrame(inner, fg_color="transparent")
            top_row.pack(fill="x")
            ctk.CTkLabel(top_row, text=icon, font=("Segoe UI Emoji", 20),
                         text_color=ACCENT_O).pack(side="left", padx=(0, 8))
            name_lbl = ctk.CTkLabel(top_row, text=title,
                                     font=("Space Mono", 12, "bold"), text_color=TEXT_HI)
            name_lbl.pack(side="left")
            ctk.CTkLabel(inner, text=desc, font=("Space Mono", 11),
                          text_color=TEXT_HI, justify="left",
                          anchor="w").pack(fill="x", padx=10, pady=(4, 0))
            self.gesture_cards[key] = {"outer": outer, "name_lbl": name_lbl, "accent": accent}

        add_gesture_card("browse", "✌️", "BROWSE / MOUSE", "Index Up: Move\nIndex+Mid: Click", ACCENT_B)
        add_gesture_card("grab",   "✊", "GRAB FILE",       "Fist to select/hold.",             ACCENT_O)
        add_gesture_card("release","👍", "TRANSFER",        "Thumb UP to send.",                ACCENT_G)
        add_gesture_card("cancel", "👎", "CANCEL",          "Thumb DOWN to reject.",            ACCENT_R)

        ctk.CTkFrame(left_col, fg_color=ACCENT_G, height=1).pack(fill="x", pady=(18, 0))
        ctk.CTkLabel(left_col, text="SESSION", font=("Space Mono", 15, "bold"),
                     text_color=ACCENT_G).pack(anchor="w", padx=70, pady=(12, 6))

        sess_card = ctk.CTkFrame(left_col, fg_color=CARD_BG,
                                   border_width=1, border_color=BORDER, corner_radius=6)
        sess_card.pack(fill="x", padx=14, pady=(0, 14))

        def _sess_row(label, value, color=TEXT_HI):
            r = ctk.CTkFrame(sess_card, fg_color="transparent")
            r.pack(fill="x", padx=12, pady=4)
            ctk.CTkLabel(r, text=label, font=("Space Mono", 12),
                          text_color=TEXT_HI).pack(side="left")
            lbl = ctk.CTkLabel(r, text=value, font=("Space Mono", 12), text_color=color)
            lbl.pack(side="right")
            return lbl

        self.sess_uptime_lbl   = _sess_row("Uptime",   "00:00:00", ACCENT_G)
        self.sess_gestures_lbl = _sess_row("Gestures", "0")
        self.sess_accuracy_lbl = _sess_row("Accuracy", "—", ACCENT_G)

        # ── CENTER PANEL ──────────────────────────────────────────────
        center_col = ctk.CTkScrollableFrame(body, fg_color=BG,
                                             scrollbar_button_color=BORDER,
                                             scrollbar_button_hover_color=ACCENT_G)
        center_col.grid(row=0, column=1, sticky="nsew")

        def section_title(parent, text):
            row = ctk.CTkFrame(parent, fg_color="transparent")
            row.pack(fill="x", padx=32, pady=(22, 10))
            ctk.CTkLabel(row, text=text, font=("Space Mono", 13, "bold"),
                          text_color=ACCENT_G).pack(side="left")
            ctk.CTkFrame(row, fg_color=ACCENT_G, height=1).pack(
                side="left", fill="x", expand=True, padx=(12, 0), pady=6)

        section_title(center_col, "SENSOR TELEMETRY")

        sensor_grid = ctk.CTkFrame(center_col, fg_color="transparent")
        sensor_grid.pack(fill="x", padx=32, pady=(0, 4))
        for c in range(3):
            sensor_grid.grid_columnconfigure(c, weight=1)

        def make_sensor_card(parent, row, col, label, value, unit,
                             fill_pct, bar_color, trend):
            card = ctk.CTkFrame(parent, fg_color=CARD_BG,
                                 corner_radius=6, border_width=0.5, border_color=ACCENT_G)
            card.grid(row=row, column=col, padx=5, pady=5, sticky="nsew")
            ctk.CTkLabel(card, text=label, font=("Space Mono", 13),
                          text_color=ACCENT_B).pack(anchor="w", padx=14, pady=(12, 0))
            val_row = ctk.CTkFrame(card, fg_color="transparent")
            val_row.pack(anchor="w", padx=14)
            val_lbl = ctk.CTkLabel(val_row, text=value,
                                    font=("Space Mono", 24, "bold"), text_color=TEXT_HI)
            val_lbl.pack(side="left")
            ctk.CTkLabel(val_row, text=f" {unit}", font=("Space Mono", 12),
                          text_color=TEXT_HI).pack(side="left")
            bar_bg   = ctk.CTkFrame(card, fg_color=BORDER, height=2, corner_radius=1)
            bar_bg.pack(fill="x", padx=14, pady=(6, 0))
            ctk.CTkFrame(bar_bg, fg_color=bar_color, height=2, corner_radius=1
                         ).place(relx=0, rely=0, relwidth=fill_pct / 100, relheight=1)
            ctk.CTkLabel(card, text=trend, font=("Space Mono", 10),
                          text_color=bar_color).pack(anchor="w", padx=14, pady=(4, 12))
            return val_lbl

        self.s_confidence = make_sensor_card(sensor_grid, 0, 0, "CONFIDENCE", "—",  "%",  0,   ACCENT_G, "Awaiting hand…")
        self.s_latency    = make_sensor_card(sensor_grid, 0, 1, "LATENCY",    "—",  "ms", 10,  ACCENT_B, "Optimal")
        self.s_fps        = make_sensor_card(sensor_grid, 0, 2, "FRAME RATE", "60", "fps",100, ACCENT_G, "Stable")
        make_sensor_card(sensor_grid, 1, 0, "HAND POINTS", "21", "pts", 100, ACCENT_O, "Full skeleton")
        self.s_model = make_sensor_card(sensor_grid, 1, 1, "MODEL LOAD",    "—", "%",  0, ACCENT_B, "GPU: Idle")
        self.s_gpm   = make_sensor_card(sensor_grid, 1, 2, "GESTURES/MIN",  "0", "/m", 0, ACCENT_G, "Normal activity")

        section_title(center_col, "TRANSFER QUEUE")
        self.queue_container = ctk.CTkScrollableFrame(
            center_col, fg_color=CARD_BG, border_width=1, border_color=BORDER,
            corner_radius=6, height=140,
            scrollbar_button_color=BORDER, scrollbar_button_hover_color=ACCENT_G,
        )
        self.queue_container.pack(fill="x", padx=32, pady=(0, 4))
        self._empty_queue_lbl = ctk.CTkLabel(
            self.queue_container, text="No transfers queued",
            font=("Space Mono", 11), text_color=TEXT_MID)
        self._empty_queue_lbl.pack(pady=18)

        section_title(center_col, "ACTIVITY LOG")
        log_card = ctk.CTkFrame(center_col, fg_color=CARD_BG,
                                  corner_radius=6, border_width=1, border_color=BORDER)
        log_card.pack(fill="x", padx=32, pady=(0, 24))
        log_hdr = ctk.CTkFrame(log_card, fg_color="transparent")
        log_hdr.pack(fill="x", padx=14, pady=(10, 0))
        ctk.CTkLabel(log_hdr, text="EVENT STREAM", font=("Space Mono", 11),
                      text_color=ACCENT_B).pack(side="left")
        live_dot = ctk.CTkFrame(log_hdr, fg_color="transparent")
        live_dot.pack(side="right")
        ctk.CTkLabel(live_dot, text="●", font=("Space Mono", 9),
                      text_color=ACCENT_G).pack(side="left", padx=(0, 4))
        ctk.CTkLabel(live_dot, text="LIVE", font=("Space Mono", 9),
                      text_color=ACCENT_G).pack(side="left")
        ctk.CTkFrame(log_card, fg_color=BORDER, height=1).pack(fill="x", pady=(8, 0))
        self.log_container = ctk.CTkFrame(log_card, fg_color="transparent")
        self.log_container.pack(fill="x")
        self._log_empty_lbl = ctk.CTkLabel(
            self.log_container, text="No events yet",
            font=("Space Mono", 12), text_color=TEXT_HI)
        self._log_empty_lbl.pack(pady=18)

        # ── RIGHT SIDEBAR ─────────────────────────────────────────────
        right_col = ctk.CTkFrame(body, fg_color=SIDE_BG, corner_radius=0)
        right_col.grid(row=0, column=2, sticky="nsew", padx=(1, 0))
        right_col.grid_rowconfigure(1, weight=1)
        right_col.grid_columnconfigure(0, weight=1)

        ctk.CTkFrame(right_col, fg_color=BORDER, height=1).grid(row=0, column=0, sticky="ew")
        right_header = ctk.CTkFrame(right_col, fg_color=SIDE_BG, corner_radius=0)
        right_header.grid(row=0, column=0, sticky="ew")
        ctk.CTkFrame(right_header, fg_color=ACCENT_G, height=1).pack(fill="x")
        ctk.CTkLabel(right_header, text="CONTROLS",
                      font=("Space Mono", 15, "bold"),
                      text_color=ACCENT_G).pack(anchor="w", padx=70, pady=(10, 8))

        right_scroll = ctk.CTkScrollableFrame(
            right_col, fg_color=SIDE_BG,
            scrollbar_button_color=BORDER,
            scrollbar_button_hover_color=ACCENT_G, corner_radius=0)
        right_scroll.grid(row=1, column=0, sticky="nsew")

        ctk.CTkButton(
            right_col, text="✖  DISCONNECT", command=self.disconnect_app,
            text_color="#FFFFFF", font=("Space Mono", 12, "bold"), height=38,
            fg_color=ACCENT_R,
            hover_color="#991B1B" if self.theme == "dark" else "#B91C1C",
            corner_radius=5
        ).grid(row=2, column=0, sticky="ew", padx=16, pady=16)

        def create_info_card(title, icon, accent, rows_data):
            card = ctk.CTkFrame(right_scroll, fg_color=CARD_BG,
                                 corner_radius=6, border_width=1, border_color=BORDER)
            card.pack(fill="x", padx=14, pady=5)
            hdr = ctk.CTkFrame(card, fg_color="transparent")
            hdr.pack(fill="x", padx=14, pady=(12, 8))
            ctk.CTkLabel(hdr, text=icon, font=("Segoe UI Emoji", 15),
                          text_color=ACCENT_B).pack(side="left", padx=(20, 6))
            ctk.CTkLabel(hdr, text=title.upper(), font=("Space Mono", 12),
                          text_color=TEXT_HI).pack(side="left")
            ctk.CTkFrame(card, fg_color=BORDER, height=1).pack(fill="x")
            labels = {}
            for k, v in rows_data:
                r = ctk.CTkFrame(card, fg_color="transparent")
                r.pack(fill="x", padx=14, pady=6)
                ctk.CTkLabel(r, text=k, font=("Space Mono", 12),
                              text_color=TEXT_HI).pack(side="left")
                lbl = ctk.CTkLabel(r, text=v, font=("Space Mono", 12), text_color=ACCENT_G)
                lbl.pack(side="right")
                labels[k] = lbl
                ctk.CTkFrame(card, fg_color=BORDER, height=1).pack(fill="x")
            return labels

        create_info_card("Target Machine", "📡", "#64748b", [
            ("Host", self.connected_device_name),
            ("IP",   self.get_local_ip()),
            ("Port", str(self.PORT)),
        ])

        file_labels = create_info_card("Selected File", "📁", "#64748b", [
            ("Name",   "No file selected"),
            ("Size",   "—"),
            ("Type",   "—"),
            ("Status", "Ready"),
        ])
        self.file_name_lbl   = file_labels["Name"]
        self.file_size_lbl   = file_labels["Size"]
        self.file_type_lbl   = file_labels["Type"]
        self.file_status_lbl = file_labels["Status"]

        ctk.CTkButton(right_scroll, text="📂  BROWSE FILE", command=self.browse_file,
                       text_color="#FFFFFF", font=("Space Mono", 15, "bold"), height=44,
                       fg_color=ACCENT_B, hover_color=ACCENT_B,
                       corner_radius=5).pack(fill="x", padx=14, pady=(20, 4))

        _disabled_col = "#2D3748" if self.theme == "dark" else "#9CA3AF"
        self.cancel_transfer_btn = ctk.CTkButton(
            right_scroll, text="✖  CANCEL TRANSFER",
            command=self._cancel_active_transfer,
            text_color="#FFFFFF", font=("Space Mono", 11, "bold"), height=34,
            fg_color=_disabled_col, hover_color=_disabled_col,
            corner_radius=5, state="disabled"
        )
        self.cancel_transfer_btn.pack(fill="x", padx=14, pady=(0, 4))

        ctk.CTkButton(
            right_scroll, text="📋  TRANSFER HISTORY",
            command=self._show_history_window,
            text_color="#FFFFFF", font=("Space Mono", 11, "bold"), height=34,
            fg_color=ACCENT_B, hover_color="#2563EB", corner_radius=5
        ).pack(fill="x", padx=14, pady=(0, 4))

        prog_wrap  = ctk.CTkFrame(right_scroll, fg_color=CARD_BG,
                                   corner_radius=6, border_width=1, border_color=BORDER)
        prog_wrap.pack(fill="x", padx=14, pady=4)
        prog_inner = ctk.CTkFrame(prog_wrap, fg_color="transparent")
        prog_inner.pack(fill="x", padx=14, pady=10)
        ctk.CTkLabel(prog_inner, text="TRANSFER PROGRESS",
                      font=("Arial", 12), text_color=TEXT_HI).pack(anchor="w", pady=(0, 6))
        self.progress_bar = ctk.CTkProgressBar(prog_inner, fg_color=BORDER,
                                                progress_color=ACCENT_G,
                                                height=5, corner_radius=2)
        self.progress_bar.pack(fill="x")
        self.progress_bar.set(0)

        sim_card = ctk.CTkFrame(right_scroll, fg_color=CARD_BG,
                                 corner_radius=6, border_width=1, border_color=BORDER)
        sim_card.pack(fill="x", padx=14, pady=5)
        sim_hdr = ctk.CTkFrame(sim_card, fg_color="transparent")
        sim_hdr.pack(fill="x", padx=14, pady=(12, 8))
        ctk.CTkLabel(sim_hdr, text="🎮", font=("Segoe UI Emoji", 15),
                      text_color=ACCENT_B).pack(side="left", padx=(20, 6))
        ctk.CTkLabel(sim_hdr, text="SIMULATOR",
                      font=("Arial", 12), text_color=TEXT_HI).pack(side="left")
        ctk.CTkFrame(sim_card, fg_color=BORDER, height=1).pack(fill="x")
        sim_frame = ctk.CTkFrame(sim_card, fg_color="transparent")
        sim_frame.pack(fill="x", padx=12, pady=14)
        sim_frame.grid_columnconfigure((0, 1, 2), weight=1)

        dk = self.theme == "dark"
        def _sim_btn(label, icon, cmd, bg, hov, tc, bc, col):
            ctk.CTkButton(sim_frame, text=f"{icon}\n{label}", height=54,
                          command=cmd, font=("Arial", 9, "bold"),
                          text_color=tc, fg_color=bg, hover_color=hov,
                          border_width=1, border_color=bc,
                          corner_radius=4).grid(row=0, column=col, padx=3, sticky="ew")

        _sim_btn("Grab",  "✊", self.on_grab_gesture,
                 "#1A1000" if dk else "#FEF3C7", "#261800" if dk else "#FDE68A",
                 ACCENT_O, ACCENT_O, 0)
        _sim_btn("Cancel","👎", self.on_cancel_gesture,
                 "#1A0808" if dk else "#FEE2E2", "#260C0C" if dk else "#FECACA",
                 ACCENT_R, ACCENT_R, 1)
        _sim_btn("Send",  "👍", self.on_release_gesture,
                 "#041410" if dk else "#ECFDF5", "#081E14" if dk else "#D1FAE5",
                 ACCENT_G, ACCENT_G, 2)

        status_labels = create_info_card("System Status", "📊", ACCENT_B, [
            ("AI Model", "Online"),
            ("Sensor",   "Active"),
            ("Queue",    "0 items"),
            ("Memory",   "—"),
        ])
        self.sys_model_lbl  = status_labels["AI Model"]
        self.sys_sensor_lbl = status_labels["Sensor"]
        self.sys_queue_lbl  = status_labels["Queue"]
        self.sys_memory_lbl = status_labels["Memory"]
        self.sys_model_lbl.configure(text_color=ACCENT_G)
        self.sys_sensor_lbl.configure(text_color=ACCENT_G)

        self.after(100, self.setup_camera)
        self.after(500, self._tick_dashboard)

    # ==========================================
    # LIVE TICK
    # ==========================================

    def _tick_dashboard(self):
        if not self.is_connected:
            return
        p       = self.T()
        elapsed = int(time.time() - self.session_start)
        h, rem  = divmod(elapsed, 3600)
        m, s    = divmod(rem, 60)
        try:
            self.sess_uptime_lbl.configure(text=f"{h:02d}:{m:02d}:{s:02d}")
            self.sess_gestures_lbl.configure(text=str(self.gesture_count))
            if self.confidence_history:
                avg_acc = int(sum(self.confidence_history) / len(self.confidence_history) * 100)
                self.sess_accuracy_lbl.configure(text=f"{avg_acc}%")
            else:
                self.sess_accuracy_lbl.configure(text="—")
            gpm = int(self.gesture_count / max(elapsed / 60, 0.01))
            self.s_gpm.configure(text=str(gpm))
            self.s_fps.configure(text=str(int(self.current_fps)))
            self.s_confidence.configure(
                text=f"{int(self.confidence * 100)}" if self.confidence > 0 else "—")
            self.s_latency.configure(
                text=str(self.latency_ms) if self.latency_ms else "—")
            self.sys_queue_lbl.configure(
                text=f"{len(self.transfer_queue_items)} item(s)")
        except Exception:
            pass

        def _fetch_sys():
            try:
                import psutil
                cpu = psutil.cpu_percent(interval=None)
                mem = int(psutil.Process().memory_info().rss / 1048576)
                self.after(0, lambda: self._apply_sys_stats(cpu, mem))
            except Exception:
                pass
        threading.Thread(target=_fetch_sys, daemon=True).start()

        if self.transfer_queue_items:
            prog = getattr(self, '_transfer_progress', 0)
            try:
                self.progress_bar.set(prog)
            except Exception:
                pass
            self._refresh_queue_ui()

        is_transferring = any(
            i.get("status") in {"Sending", "Receiving"}
            for i in self.transfer_queue_items
        )
        try:
            btn = getattr(self, 'cancel_transfer_btn', None)
            if btn:
                disabled_col = "#2D3748" if self.theme == "dark" else "#9CA3AF"
                if is_transferring:
                    btn.configure(state="normal", fg_color=p["ACCENT_O"],
                                  hover_color="#B45309" if self.theme == "dark" else "#D97706",
                                  text_color="#FFFFFF")
                else:
                    btn.configure(state="disabled", fg_color=disabled_col,
                                  hover_color=disabled_col, text_color="#FFFFFF")
        except Exception:
            pass

        self.after(1000, self._tick_dashboard)

    def _apply_sys_stats(self, cpu, mem):
        try:
            if hasattr(self, 's_model') and self.s_model.winfo_exists():
                self.s_model.configure(text=str(int(cpu)))
            if hasattr(self, 'sys_memory_lbl') and self.sys_memory_lbl.winfo_exists():
                self.sys_memory_lbl.configure(text=f"{mem} MB")
        except Exception:
            pass

    def _pulse_dot(self, canvas, color, bright=True):
        try:
            if not canvas.winfo_exists():
                return
            canvas.delete("all")
            c = color if bright else self.T()["dot_dim"]
            canvas.create_oval(1, 1, 9, 9, fill=c, outline="")
            self.after(900, lambda: self._pulse_dot(canvas, color, not bright))
        except Exception:
            return

    # ==========================================
    # DISCONNECT
    # ==========================================

    def disconnect_app(self):
        if self.is_connected:
            if not messagebox.askyesno(
                "Disconnect",
                "Are you sure you want to disconnect from your partner?",
                icon="warning"
            ):
                return
        self._cam_thread_running = False
        self.use_camera          = False
        self._stop_heartbeat()
        if self.is_connected:
            try:
                import json, struct
                s = self.get_socket()
                if s:
                    data = json.dumps({"type": "COMMAND", "cmd": "PARTNER_OFFLINE",
                                       "sender": self.device_name}).encode()
                    s.send(struct.pack('!I', len(data)))
                    s.send(data)
                    s.close()
            except Exception:
                pass
            self.audio.speak_urgent("Disconnected from partner")
        self.is_connected = False
        if hasattr(self, 'cap') and self.cap:
            self.cap.release()
            self.cap = None
        self.show_mode_selection_screen()

    # ==========================================
    # GESTURE HIGHLIGHT
    # ==========================================

    def highlight_gesture(self, active_key):
        if getattr(self, '_last_active_gesture', "NONE") == active_key:
            return
        self._last_active_gesture = active_key
        _p      = self.T()
        CARD_BG = _p["CARD_BG"]; BORDER  = _p["BORDER"]
        SIDE_BG = _p["SIDE_BG"]; TEXT_HI = _p["TEXT_HI"]
        for key, data in self.gesture_cards.items():
            try:
                if key == active_key:
                    data["outer"].configure(fg_color=SIDE_BG,
                                             border_color=data["accent"], border_width=2)
                    data["name_lbl"].configure(text_color=data["accent"])
                else:
                    data["outer"].configure(fg_color=CARD_BG,
                                             border_color=BORDER, border_width=1)
                    data["name_lbl"].configure(text_color=TEXT_HI)
            except Exception:
                pass

    # ==========================================
    # ACTIVITY LOG
    # ==========================================

    def _add_log_event(self, badge, badge_color, text, gesture_icon=""):
        ts = datetime.now().strftime("%H:%M:%S")
        self.activity_log.append((ts, badge, badge_color, text, gesture_icon))
        if len(self.activity_log) > 20:
            self.activity_log = self.activity_log[-20:]

        if not hasattr(self, 'log_container') or not self.log_container.winfo_exists():
            return

        lbl = getattr(self, '_log_empty_lbl', None)
        if lbl and lbl.winfo_exists():
            lbl.destroy()

        _p = self.T()
        BORDER   = _p["BORDER"]
        TEXT_MID = _p["TEXT_MID"]
        TEXT_DIM = _p["TEXT_DIM"]

        row = ctk.CTkFrame(self.log_container, fg_color="transparent")
        ctk.CTkLabel(row, text=ts,    font=("Courier", 9), text_color=TEXT_MID, width=56).pack(side="left")
        ctk.CTkLabel(row, text=badge, font=("Courier", 9), text_color=badge_color, width=52).pack(side="left", padx=(6, 8))
        ctk.CTkLabel(row, text=text,  font=("Arial", 12),  text_color=TEXT_DIM,  anchor="w").pack(side="left", fill="x", expand=True)
        if gesture_icon:
            ctk.CTkLabel(row, text=gesture_icon, font=("Courier", 9),
                          text_color=TEXT_MID).pack(side="right", padx=(0, 4))

        existing = self.log_container.winfo_children()
        row.pack(fill="x", padx=14, pady=2)
        if existing:
            row.pack(fill="x", padx=14, pady=2, before=existing[0])
            ctk.CTkFrame(self.log_container, fg_color=BORDER, height=1
                         ).pack(fill="x", before=existing[0])

        children = self.log_container.winfo_children()
        while len(children) > 40:
            children[-1].destroy()
            children = self.log_container.winfo_children()

    # ==========================================
    # TRANSFER QUEUE UI
    # ==========================================

    def _refresh_queue_ui(self):
        if not hasattr(self, 'queue_container') or not self.queue_container.winfo_exists():
            return

        _p       = self.T()
        SIDE_BG  = _p["SIDE_BG"];  BORDER   = _p["BORDER"]
        TEXT_HI  = _p["TEXT_HI"];  TEXT_MID = _p["TEXT_MID"]
        ACCENT_G = _p["ACCENT_G"]; ACCENT_O = _p["ACCENT_O"]; ACCENT_R = _p["ACCENT_R"]

        cached        = getattr(self, '_queue_widget_refs', {})
        current_names = [i["name"] for i in self.transfer_queue_items]

        if self.transfer_queue_items and current_names == list(cached.keys()):
            for item in self.transfer_queue_items:
                refs = cached.get(item["name"])
                if not refs:
                    continue
                try:
                    pct    = item.get("progress", 0) / 100
                    status = item.get("status", "Waiting")
                    color  = (ACCENT_G if status in ("Sending", "Receiving", "Done")
                              else ACCENT_R if status == "Failed" else ACCENT_O)
                    refs["bar_fill"].place_configure(relwidth=pct)
                    refs["status_lbl"].configure(text=status, text_color=color)
                except Exception:
                    pass
            return

        self._queue_widget_refs = {}
        for w in self.queue_container.winfo_children():
            w.destroy()

        if not self.transfer_queue_items:
            ctk.CTkLabel(self.queue_container, text="No transfers queued",
                          font=("Arial", 12), text_color=TEXT_MID).pack(pady=18)
            return

        for item in self.transfer_queue_items:
            row = ctk.CTkFrame(self.queue_container, fg_color=SIDE_BG,
                                corner_radius=6, border_width=1,
                                border_color=BORDER, height=58)
            row.pack(fill="x", pady=3, padx=4)
            row.pack_propagate(False)

            ext  = os.path.splitext(item["name"])[1].lower()
            icon = ("🖼" if ext in (".png", ".jpg", ".jpeg", ".gif", ".bmp")
                    else "📄" if ext in (".docx", ".pdf", ".txt", ".doc")
                    else "📦")

            ctk.CTkLabel(row, text=icon, font=("Segoe UI Emoji", 18),
                          width=38).pack(side="left", padx=(10, 2), pady=10)

            pct    = item.get("progress", 0) / 100
            status = item.get("status", "Waiting")
            color  = (ACCENT_G if status in ("Sending", "Receiving", "Done")
                      else ACCENT_R if status == "Failed" else ACCENT_O)

            pframe = ctk.CTkFrame(row, fg_color="transparent", width=88)
            pframe.pack(side="right", padx=10, pady=10)
            pframe.pack_propagate(False)
            bar_bg   = ctk.CTkFrame(pframe, fg_color=BORDER, height=3, corner_radius=1)
            bar_bg.pack(fill="x", pady=(4, 2))
            bar_fill = ctk.CTkFrame(bar_bg, fg_color=color, height=3, corner_radius=1)
            bar_fill.place(relx=0, rely=0, relwidth=pct, relheight=1)
            status_lbl = ctk.CTkLabel(pframe, text=status, font=("Courier", 9),
                                       text_color=color)
            status_lbl.pack(anchor="e")

            info = ctk.CTkFrame(row, fg_color="transparent")
            info.pack(side="left", fill="both", expand=True, pady=10)
            display_name = item["name"] if len(item["name"]) <= 28 else item["name"][:25] + "…"
            ctk.CTkLabel(info, text=display_name, font=("Courier", 11, "bold"),
                          text_color=TEXT_HI, anchor="w").pack(anchor="w", padx=4)
            ctk.CTkLabel(info, text=fmt_size(item["size"]),
                          font=("Courier", 9), text_color=TEXT_MID,
                          anchor="w").pack(anchor="w", padx=4)

            self._queue_widget_refs[item["name"]] = {
                "bar_fill":   bar_fill,
                "status_lbl": status_lbl,
            }

    # ==========================================
    # STATUS / LABEL HELPERS
    # ==========================================

    def update_status(self, text, color="#94A3B8"):
        lbl = getattr(self, 'file_status_lbl', None)
        if lbl:
            try:
                lbl.configure(text=text, text_color=color)
            except Exception:
                pass

    def _update_file_labels(self, name, size, ftype, status=None):
        for attr, val in (('file_name_lbl', name), ('file_size_lbl', size),
                          ('file_type_lbl', ftype)):
            lbl = getattr(self, attr, None)
            if lbl:
                try: lbl.configure(text=val)
                except Exception: pass
        if status:
            lbl = getattr(self, 'file_status_lbl', None)
            if lbl:
                try: lbl.configure(text=status)
                except Exception: pass

    # ==========================================
    # CANCEL TRANSFER
    # ==========================================

    def _cancel_active_transfer(self):
        if self._cancel_transfer:
            return
        if not messagebox.askyesno(
            "Cancel Transfer",
            "Are you sure you want to cancel the active transfer?",
            icon="warning"
        ):
            return
        self._cancel_transfer = True
        self._add_log_event("CANCEL", self.T()["ACCENT_O"],
                            "Transfer cancellation requested", "✖")
        self.update_status("Cancelling…", self.T()["ACCENT_O"])

    # ==========================================
    # TRANSFER HISTORY WINDOW
    # ==========================================

    def _show_history_window(self):
        win = ctk.CTkToplevel(self)
        win.title("Transfer History")
        win.geometry("680x500")
        win.attributes("-topmost", True)
        p = self.T()
        win.configure(fg_color=p["BG"])

        hdr = ctk.CTkFrame(win, fg_color=p["SIDE_BG"], corner_radius=0)
        hdr.pack(fill="x")
        ctk.CTkLabel(hdr, text="📋  TRANSFER HISTORY",
                     font=("Space Mono", 15, "bold"),
                     text_color=p["ACCENT_G"]).pack(side="left", padx=20, pady=14)

        def _clear():
            self.transfer_history.clear()
            self._save_history()
            scroll.destroy()
            _build_list(win)

        ctk.CTkButton(hdr, text="🗑 Clear", width=80, height=30,
                      font=("Space Mono", 11), fg_color=p["ACCENT_R"],
                      hover_color="#991B1B", text_color="#FFFFFF",
                      corner_radius=4, command=_clear).pack(side="right", padx=16, pady=10)
        ctk.CTkFrame(win, fg_color=p["BORDER"], height=1).pack(fill="x")

        def _build_list(parent):
            nonlocal scroll
            scroll = ctk.CTkScrollableFrame(
                parent, fg_color=p["BG"],
                scrollbar_button_color=p["BORDER"],
                scrollbar_button_hover_color=p["ACCENT_B"]
            )
            scroll.pack(fill="both", expand=True)

            if not self.transfer_history:
                ctk.CTkLabel(scroll, text="No transfer history yet.",
                             font=("Space Mono", 13),
                             text_color=p["TEXT_MID"]).pack(pady=40)
                return

            for rec in reversed(self.transfer_history):
                row = ctk.CTkFrame(scroll, fg_color=p["CARD_BG"],
                                   corner_radius=6, border_width=1,
                                   border_color=p["BORDER"], height=52)
                row.pack(fill="x", padx=14, pady=3)
                row.pack_propagate(False)

                dir_icon = "📤" if rec["direction"] == "SENT" else "📥"
                st_color = (p["ACCENT_G"] if rec["status"] == "Done"
                            else p["ACCENT_R"] if rec["status"] == "Failed"
                            else p["ACCENT_O"])

                ctk.CTkLabel(row, text=dir_icon, font=("Segoe UI Emoji", 18),
                             width=36).pack(side="left", padx=(10, 4))

                info = ctk.CTkFrame(row, fg_color="transparent")
                info.pack(side="left", fill="both", expand=True, pady=6)

                fname   = rec["filename"]
                display = fname if len(fname) <= 30 else fname[:27] + "…"
                ctk.CTkLabel(info, text=display,
                             font=("Courier", 11, "bold"),
                             text_color=p["TEXT_HI"], anchor="w").pack(anchor="w", padx=4)

                sz   = rec.get("filesize", 0)
                meta = f"{rec['timestamp']}  •  {fmt_size(sz)}  •  {rec.get('partner','?')}"
                ctk.CTkLabel(info, text=meta, font=("Courier", 9),
                             text_color=p["TEXT_MID"], anchor="w").pack(anchor="w", padx=4)

                ctk.CTkLabel(row, text=rec["status"],
                             font=("Space Mono", 10, "bold"),
                             text_color=st_color, width=72).pack(side="right", padx=12)

        scroll = None
        _build_list(win)

    # ==========================================
    # FILE BROWSE / GIF HELPER
    # ==========================================

    def animate_gif(self, label, frames, frame_idx=0):
        if not hasattr(self, 'helper_window') or not self.helper_window.winfo_exists():
            return
        label.configure(image=frames[frame_idx])
        self.after(50, self.animate_gif, label, frames, (frame_idx + 1) % len(frames))

    def browse_file(self):
        if self.is_browsing:
            return
        self.is_browsing = True
        self.audio.speak("Opening Browser. Use index finger to move, pinch to click.")

        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h   = 250, 250
        self.helper_window = ctk.CTkToplevel(self)
        self.helper_window.title("Gesture Guide")
        self.helper_window.geometry(f"{w}x{h}+{sw - w - 20}+{sh - h - 60}")
        self.helper_window.attributes("-topmost", True)
        self.helper_window.overrideredirect(True)
        self.helper_window.configure(fg_color="#0D1318")

        def start_move(event):
            self.helper_window.start_x = event.x_root - self.helper_window.winfo_x()
            self.helper_window.start_y = event.y_root - self.helper_window.winfo_y()

        def do_move(event):
            self.helper_window.geometry(
                f"+{event.x_root - self.helper_window.start_x}"
                f"+{event.y_root - self.helper_window.start_y}"
            )

        self.helper_window.bind("<Button-1>", start_move)
        self.helper_window.bind("<B1-Motion>", do_move)

        for widget_class, kwargs, bind in [
            (ctk.CTkLabel,
             dict(text="🖱️ Mouse Mode", font=("Arial", 14, "bold"), text_color="#00D296"),
             dict(pady=(15, 5))),
            (ctk.CTkLabel,
             dict(text="Index Up: Move\nIndex + Middle: Click",
                  font=("Arial", 11), text_color="#64748B"),
             dict(pady=(0, 10))),
        ]:
            lbl = widget_class(self.helper_window, **kwargs)
            lbl.pack(**bind)
            lbl.bind("<Button-1>", start_move)
            lbl.bind("<B1-Motion>", do_move)

        try:
            if self._gif_frames_cache is None:
                gif_image = Image.open(
                    os.path.join(os.path.dirname(__file__), "..", "assets", "mouse_tutorial.gif")
                )
                frames = []
                for i in range(gif_image.n_frames):
                    gif_image.seek(i)
                    frame_rgba = gif_image.convert("RGBA").resize((150, 150), Image.LANCZOS)
                    frames.append(ctk.CTkImage(light_image=frame_rgba,
                                               dark_image=frame_rgba, size=(150, 150)))
                self._gif_frames_cache = frames
            gif_label = ctk.CTkLabel(self.helper_window, text="")
            gif_label.pack()
            gif_label.bind("<Button-1>", start_move)
            gif_label.bind("<B1-Motion>", do_move)
            self.animate_gif(gif_label, self._gif_frames_cache)
        except Exception:
            err_lbl = ctk.CTkLabel(self.helper_window,
                                    text="[mouse_tutorial.gif Missing]",
                                    text_color="#EF4444")
            err_lbl.pack()
            err_lbl.bind("<Button-1>", start_move)
            err_lbl.bind("<B1-Motion>", do_move)

        self.after(500, self._open_file_dialog)

    def _open_file_dialog(self):
        filename = filedialog.askopenfilename()

        if hasattr(self, 'helper_window') and self.helper_window.winfo_exists():
            self.helper_window.destroy()

        self.is_browsing      = False
        self.last_action_time = time.time()

        if filename:
            self.selected_file   = filename
            short_name           = os.path.basename(filename)
            name_without_ext     = os.path.splitext(short_name)[0]
            filesize             = os.path.getsize(filename)
            ext                  = os.path.splitext(short_name)[1].upper().lstrip('.') or "File"
            size_str             = fmt_size(filesize)

            words        = name_without_ext.replace('_', ' ').replace('-', ' ').split()
            spoken_words = [w for w in words if not w.isdigit()][:2]
            spoken_name  = ' '.join(spoken_words) if spoken_words else name_without_ext
            self.audio.speak(f"File {spoken_name} selected")
            self._update_file_labels(short_name, size_str, ext, "Ready to send")
            self._add_log_event("GRAB", "#F59E0B", f"{short_name[:22]} selected", "📁")

            self.transfer_queue_items.append({
                "name": short_name, "size": filesize,
                "progress": 0, "status": "Waiting"
            })
            self._refresh_queue_ui()
"""
gestures.py — Camera capture, MediaPipe hand tracking, and gesture dispatch for AirShare.
"""

import time
import math
import queue
import threading
from collections import deque

import cv2
import numpy as np
import pyautogui


class GestureMixin:
    """
    Mixin added to GestureFileTransfer.
    Provides camera setup, the background camera worker, gesture polling,
    and the four gesture handlers.
    """

    # ==========================================
    # CAMERA SETUP
    # ==========================================

    def setup_camera(self):
        """Try camera index 1 (external) first, fall back to index 0 (built-in)."""
        for idx in (1, 0):
            self.cap = cv2.VideoCapture(idx)
            if self.cap.isOpened():
                break
        if not self.cap.isOpened():
            self.update_status("Camera Failed", "#EF4444")
            return
        self._gesture_queue     = queue.Queue(maxsize=2) # Camera Thread and UI Thread (Box camera sendonly fresh data so UI Thread easily process it)
        self._cam_thread_running = True
        threading.Thread(target=self._camera_worker, daemon=True).start()
        self.after(30, self._poll_gesture_queue)

    # ==========================================
    # BACKGROUND CAMERA THREAD
    # ==========================================

    def _camera_worker(self):
        """Captures frames, runs MediaPipe, pushes results to the gesture queue."""
        cam_w, cam_h = 640, 480
        x_in  = (self.frameR, cam_w - self.frameR)
        y_in  = (self.frameR, cam_h - self.frameR)
        x_out = (0, self.wScr)
        y_out = (0, self.hScr)

        while self._cam_thread_running and self.use_camera:
            t0 = time.time()

            ret, frame = self.cap.read()
            if not ret:
                time.sleep(0.05)
                continue

            frame     = cv2.resize(frame, (cam_w, cam_h))
            frame     = cv2.flip(frame, 1)
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results   = self.hands.process(rgb_frame)

            active_gesture = None
            confidence     = 0.0

            if results.multi_hand_landmarks:
                for hand_idx, hand_landmarks in enumerate(results.multi_hand_landmarks):
                    lm_list = [
                        [idx, int(lm.x * cam_w), int(lm.y * cam_h)]
                        for idx, lm in enumerate(hand_landmarks.landmark)
                    ]
                    try:
                        confidence = float(
                            results.multi_handedness[hand_idx].classification[0].score
                        )
                    except Exception:
                        confidence = 0.99

                    if not lm_list:
                        continue

                    fingers = self.get_fingers_up(lm_list)

                    if self.is_browsing:
                        if fingers[1] == 1 and fingers[2] == 0:
                            x1, y1 = lm_list[8][1], lm_list[8][2] # lm_list[8] --> index finger top, lm_list[8][1] --> x(width of finger),lm_list[8][2] --> y(height of finger)
                            x3 = np.interp(x1, x_in, x_out) #Linear Interpolation (map the virtual mousepad with the screen of the laptop)
                            y3 = np.interp(y1, y_in, y_out)
                            self.clocX = self.plocX + (x3 - self.plocX) / self.smoothening # prevent vibrate and shake
                            self.clocY = self.plocY + (y3 - self.plocY) / self.smoothening
                            try:
                                pyautogui.moveTo(self.clocX, self.clocY)
                            except Exception:
                                pass
                            self.plocX, self.plocY = self.clocX, self.clocY

                        if fingers[1] == 1 and fingers[2] == 1:
                            length = math.hypot(
                                lm_list[8][1] - lm_list[12][1],
                                lm_list[8][2] - lm_list[12][2],
                            )
                            if length < 40:
                                pyautogui.click()
                            else:
                                scrollY = lm_list[8][2]
                                if self.prevScrollY != 0:
                                    diff = scrollY - self.prevScrollY
                                    if abs(diff) > 5:
                                        pyautogui.scroll(int(diff * -2))
                                self.prevScrollY = scrollY
                    else:
                        four_closed = (
                            fingers[1] == 0 and fingers[2] == 0
                            and fingers[3] == 0 and fingers[4] == 0
                        )
                        if four_closed:
                            thumb_y       = lm_list[4][2]
                            fist_top_y    = min(lm_list[5][2], lm_list[17][2])
                            fist_bottom_y = max(lm_list[5][2], lm_list[17][2])
                            if thumb_y < (fist_top_y - 15):
                                active_gesture = "release"
                            elif thumb_y > (fist_bottom_y + 15):
                                active_gesture = "cancel"
                            else:
                                active_gesture = "grab"
                        elif fingers[1] == 1 and fingers[2] == 1 and fingers[3] == 0:
                            active_gesture = "browse"

            if self._gesture_queue.full():
                try:
                    self._gesture_queue.get_nowait()
                except Exception:
                    pass
            try:
                self._gesture_queue.put_nowait({
                    "gesture":    active_gesture,
                    "confidence": confidence,
                    "elapsed":    time.time() - t0,
                })
            except Exception:
                pass

            remaining = 0.033 - (time.time() - t0)
            if remaining > 0:
                time.sleep(remaining)

    # ==========================================
    # UI-THREAD GESTURE POLL
    # ==========================================

    def _poll_gesture_queue(self):
        """Called on the UI thread every 30 ms. Reads from the gesture queue."""
        if not self.use_camera:
            return
        try:
            result = self._gesture_queue.get_nowait()
        except Exception:
            self.after(30, self._poll_gesture_queue)
            return

        gesture    = result["gesture"]
        confidence = result["confidence"]
        elapsed    = result["elapsed"]

        self.confidence = confidence
        if confidence > 0:
            self.confidence_history.append(confidence)
        self.frame_times.append(elapsed)
        avg = sum(self.frame_times) / len(self.frame_times) if self.frame_times else 0.033
        self.current_fps = min(60, int(1 / avg)) if avg > 0 else 60
        self.latency_ms  = int(avg * 1000)

        current_time = time.time()

        if gesture == "release":
            self.is_grabbing = False
            if (self.was_grabbing or self.remote_has_file) and \
                    (current_time - self.last_action_time > self.action_cooldown):
                self.on_release_gesture()
                self.last_action_time = current_time

        elif gesture == "cancel":
            self.is_grabbing = False
            if (self.selected_file or self.remote_has_file) and \
                    (current_time - self.last_action_time > self.action_cooldown):
                self.on_cancel_gesture()
                self.last_action_time = time.time()

        elif gesture == "grab":
            self.is_grabbing = True
            if not self.was_grabbing:
                if self.selected_file:
                    self.on_grab_gesture()
                else:
                    if current_time - self.last_action_time > self.action_cooldown:
                        self.on_grab_gesture()
                        self.last_action_time = current_time

        elif gesture == "browse":
            if current_time - self.last_action_time > self.action_cooldown \
                    and not self.selected_file:
                self.browse_file()
                self.last_action_time = current_time

        if gesture:
            self.gesture_count += 1

        self.was_grabbing = self.is_grabbing
        self.highlight_gesture(gesture)
        self.after(30, self._poll_gesture_queue)

    # ==========================================
    # FINGER DETECTION
    # ==========================================

    @staticmethod
    def     get_fingers_up(lm) -> tuple:
        """Return a 5-tuple (thumb, index, middle, ring, pinky) — 1=up, 0=down."""
        return (
            1 if lm[4][0]  < lm[3][0]  else 0,  # thumb  (x-axis)
            1 if lm[8][2]  < lm[6][2]  else 0,  # index
            1 if lm[12][2] < lm[10][2] else 0,  # middle
            1 if lm[16][2] < lm[14][2] else 0,  # ring
            1 if lm[20][2] < lm[18][2] else 0,  # pinky
        )

    # ==========================================
    # GESTURE ACTION HANDLERS
    # ==========================================

    def on_grab_gesture(self):
        if not self.selected_file:
            self.audio.speak_urgent("Please select a file first")
            self.update_status("No file selected!", self.T()["ACCENT_R"])
            self.after(2000, lambda: self.update_status("System Ready...", "#94A3B8"))
            return
        self.update_status("File SELECTED!", "#2EF50B")
        self.audio.speak("File is selected")
        self.send_command("STATUS_GRABBED")
        self._add_log_event("GRAB", "#F59E0B", "File grabbed and held", "✊")

    def on_release_gesture(self):
        if self.remote_has_file:
            self.update_status("Requesting...", "#F59E0B")
            self.audio.speak("Requesting file")
            self.send_command("REQUEST_FILE")
            self.remote_has_file = False
            self._add_log_event("SEND", "#00D296",
                                "File transfer requested from partner", "👍")
        elif self.selected_file:
            self.audio.speak("Waiting for partner")
            self.update_status("Waiting...", self.T()["TEXT_MID"])
            self._add_log_event("SEND", "#00D296",
                                "Awaiting partner to request file", "👍")
        else:
            self.audio.speak_urgent("Please select a file first")
            self.update_status("No file selected!", self.T()["ACCENT_R"])
            self.after(2000, lambda: self.update_status("System Ready...", "#94A3B8"))

    def on_cancel_gesture(self):
        from tkinter import messagebox
        if self.remote_has_file:
            confirm = messagebox.askyesno(
                "Refuse Transfer",
                "Your partner is offering a file.\nAre you sure you want to refuse it?",
                icon="warning"
            )
            if not confirm:
                return
            self.send_command("TRANSFER_REJECTED")
            self.remote_has_file = False
            self.audio.speak("Transfer refused")
            self.update_status("Refused", "#EF4444")
            self.after(0, lambda: self.progress_bar.set(0))
            self._add_log_event("CANCEL", "#EF4444", "Transfer refused by gesture", "👎")
            self.transfer_queue_items = []
            self._refresh_queue_ui()
            self.after(2000, lambda: self.update_status("System Ready...", "#94A3B8"))

        elif self.selected_file or self.is_grabbing:
            is_transferring = any(
                i.get("status") in {"Sending", "Receiving"}
                for i in self.transfer_queue_items
            )
            msg = (
                "A file transfer is in progress.\nAre you sure you want to cancel it?"
                if is_transferring else
                "Are you sure you want to cancel and deselect the current file?"
            )
            confirm = messagebox.askyesno("Cancel", msg, icon="warning")
            if not confirm:
                return
            if is_transferring:
                self._cancel_transfer = True
            self.selected_file = None
            self.is_grabbing   = False
            self.was_grabbing  = False
            self.audio.speak("Action cancelled")
            self.update_status("Cancelled", "#EF4444")
            self.after(0, lambda: self.progress_bar.set(0))
            self._update_file_labels("No file selected", "—", "—")
            self._add_log_event("CANCEL", "#EF4444", "Action cancelled by gesture", "👎")
            self.transfer_queue_items = []
            self._refresh_queue_ui()
            self.after(2000, lambda: self.update_status("System Ready...", "#94A3B8"))

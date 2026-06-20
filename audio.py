"""
audio.py — Voice feedback engine for AirShare.

Uses pyttsx3 for fully offline, always-available voice feedback.
"""

import threading
import queue

class AudioFeedback:
    PHRASES = {
        "System Initialized":           "Ready to go!",
        "WIFI Mode Selected":           "Wi-Fi mode activated.",
        "BLUETOOTH Mode Selected":      "Bluetooth mode activated.",
        "Scanning for devices":         "Looking for nearby devices.",
        "Connected to partner":         "Connected! You're all set.",
        "Opening Browser. Use index finger to move, pinch to click.":
                                        "Mouse mode on. Point to move, pinch to click.",
        "File is selected":             "Got it, file is locked in.",
        "Requesting file":              "Requesting the file now.",
        "Waiting for partner":          "Waiting for your partner to grab it.",
        "Transfer refused":             "Transfer was turned down.",
        "Partner refused the file":     "Your partner declined the file.",
        "Partner has a file":           "Your partner is holding a file.",
        "Action cancelled":             "All clear, action cancelled.",
        "Sending file":                 "Sending your file now.",
        "Transfer Complete":            "Done! Your file was delivered.",
        "Transfer Failed":              "Something went wrong with the transfer.",
        "File Received":                "File received and saved.",
        "Disconnected from partner":    "Connection closed. See you next time.",
        "Connection Failed":            "Could not reach the other device.",
        "Please select a file first":   "Please select a file before doing that.",
        "Partner disconnected":         "Your partner has disconnected from the session.",
    }

    def __init__(self):
        self._q        = queue.PriorityQueue()
        self._counter  = 0
        threading.Thread(target=self._worker, daemon=True).start()

    # ── Private helpers ───────────────────────────────────────────────────────

    def _resolve(self, text: str) -> str:
        return self.PHRASES.get(text, text)

    def _try_pyttsx3(self, text: str) -> bool:
        """Speak via pyttsx3 — fully offline."""
        try:
            import pyttsx3
            engine = pyttsx3.init()
            engine.setProperty('rate', 155)
            engine.setProperty('volume', 1.0)
            voices = engine.getProperty('voices')
            for v in voices:
                if any(k in v.name.lower() for k in ("zira", "jenny", "aria", "hazel")):
                    engine.setProperty('voice', v.id)
                    break
            engine.say(text)
            engine.runAndWait()
            return True
        except Exception as e:
            print(f"[pyttsx3] {e}")
            return False

    def _worker(self):
        print("[AudioFeedback] Engine: pyttsx3")

        while True:
            priority, count, text = self._q.get()
            if text is None:
                break

            # Drain queue — keep only highest priority item
            while not self._q.empty():
                try:
                    np_, nc_, nt_ = self._q.get_nowait()
                    if nt_ is None:
                        self._q.task_done()
                        return
                    if np_ < priority:
                        priority, count, text = np_, nc_, nt_
                    self._q.task_done()
                except Exception:
                    break

            try:
                self._try_pyttsx3(text)
            except Exception as e:
                print(f"[AudioFeedback worker] {e}")
            finally:
                self._q.task_done()

    # ── Public API ────────────────────────────────────────────────────────────

    def speak(self, text: str, priority: int = 5):
        """Queue text for speech. Lower priority number = spoken sooner."""
        friendly = self._resolve(text)
        self._counter += 1
        self._q.put((priority, self._counter, friendly))

    def speak_urgent(self, text: str):
        """Priority speech — pre-empts all queued messages."""
        self.speak(text, priority=1)

    def stop(self):
        """Gracefully shut down the worker thread."""
        self._q.put((0, 0, None))


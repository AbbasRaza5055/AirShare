"""
network.py — All networking logic for AirShare.

Covers:
  - TCP file server + client
  - UDP broadcast discovery
  - Heartbeat / reconnect
  - Transfer history (load / save / record)
  - handle_client dispatcher
"""

import os
import json
import socket
import struct
import threading
import time
from datetime import datetime


class NetworkMixin:
    # ==========================================
    # UTILITY
    # ==========================================
# To find out the Wi-Fi or LAN IP Address of the device
    def get_local_ip(self) -> str:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM) #UDP
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return "127.0.0.1"

# To make the path of communication to other device
    def get_socket(self):
        if not self.connected_device_info:
            return None
        try:
            info = self.connected_device_info
            if info['type'] == 'WIFI':
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM) #TCP
                s.settimeout(5)
                s.connect((info['ip'], info['port']))
                return s
            if info['type'] == 'BLUETOOTH':
                try:
                    import bluetooth
                    s = bluetooth.BluetoothSocket(bluetooth.RFCOMM)
                    s.connect((info['addr'], info['channel']))
                    return s
                except ImportError:
                    return None
        except Exception as e:
            print(f"Socket Error: {e}")
        return None

    # ==========================================
    # COMMAND SENDER
    # ==========================================

    def send_command(self, cmd_type: str):
        def network_task():
            s = self.get_socket()
            if not s:
                self.audio.speak_urgent("Connection Failed")
                self.after(0, lambda: self.update_status("Connection Failed", "#EF4444"))
                return
            try:
                data = json.dumps({
                    "type": "COMMAND",
                    "cmd":  cmd_type,
                    "sender": self.device_name,
                }).encode()
                s.send(struct.pack('!I', len(data)))
                s.send(data)
                s.close()
            except Exception as e:
                print(f"Command Error: {e}")
        threading.Thread(target=network_task, daemon=True).start()

    # ==========================================
    # FILE TRANSFER — SENDER
    # ==========================================

    def initiate_file_transfer(self):
        """Runs on a background thread. All UI updates go through self.after(0,...)."""
        if not self.selected_file:
            return
        filepath = self.selected_file
        s = self.get_socket()
        if not s:
            return

        self._cancel_transfer = False

        try:
            filename = os.path.basename(filepath)
            filesize = os.path.getsize(filepath)
            self.audio.speak("Sending file")

            q_item = next(
                (i for i in self.transfer_queue_items if i["name"] == filename), None
            )
            if q_item is None:
                q_item = {"name": filename, "size": filesize, "progress": 0, "status": "Sending"}
                self.transfer_queue_items.append(q_item)
            else:
                q_item["status"]   = "Sending"
                q_item["progress"] = 0
            self.after(0, self._refresh_queue_ui)

            header = json.dumps({
                'type':     'FILE',
                'filename': filename,
                'filesize': filesize,
                'offset':   0,
                'sender':   self.device_name,
            }).encode()
            s.send(struct.pack('!I', len(header)))
            s.send(header)

            bytes_sent = 0
            CHUNK = 262144 # divide the file in chunks to prevent load on memory
            with open(filepath, 'rb') as f:
                f.seek(0)
                while True:
                    if self._cancel_transfer:
                        q_item["status"] = "Cancelled"
                        self.after(0, self._refresh_queue_ui)
                        self._record_history("SENT", filename, filesize, "Cancelled",
                                             getattr(self, 'connected_device_name', '?'))
                        s.close()
                        def _on_cancel():
                            self.progress_bar.set(0)
                            self._transfer_progress = 0
                            self.update_status("Transfer Cancelled", "#F59E0B")
                            self.selected_file = None
                            self.is_grabbing = self.was_grabbing = False
                            self._update_file_labels("No file selected", "—", "—", "Cancelled")
                            self._add_log_event("CANCEL", "#F59E0B",
                                                f"{filename[:22]} cancelled", "✖")
                            self.after(2000, lambda: self.update_status("System Ready...", "#94A3B8"))
                            self.after(3000, self._clear_done_queue)
                        self.after(0, _on_cancel)
                        return

                    chunk = f.read(CHUNK)
                    if not chunk:
                        break
                    s.send(chunk)
                    bytes_sent += len(chunk)
                    q_item["progress"] = int(bytes_sent / filesize * 100) if filesize > 0 else 100
                    self._transfer_progress = bytes_sent / filesize if filesize > 0 else 1

            s.close()
            q_item["status"] = "Done"
            self.audio.speak_urgent("Transfer Complete")
            self._record_history("SENT", filename, filesize, "Done",
                                 getattr(self, 'connected_device_name', '?'))

            fn = filename
            def _on_success():
                self.update_status("Transfer Complete", "#00D296")
                self._add_log_event("SEND", "#00D296",
                                    f"{fn[:22]} transferred successfully", "👍")
                self.selected_file = None
                self.is_grabbing = self.was_grabbing = False
                self._update_file_labels("No file selected", "—", "—", "Ready")
                self.progress_bar.set(0)
                self._transfer_progress = 0
                self._refresh_queue_ui()
                
                #  Show Sender Toast ---
                if hasattr(self, 'show_modern_success_toast'):
                    self.show_modern_success_toast(fn, action="Sent")
                # -----------------------------------

                self.after(3000, lambda: self.update_status("System Ready...", "#94A3B8"))
                self.after(5000, self._clear_done_queue)
            self.after(0, _on_success)

        except Exception as e:
            print(f"Transfer Error: {e}")
            self.audio.speak_urgent("Transfer Failed")
            self._record_history("SENT", os.path.basename(filepath), 0, "Failed",
                                 getattr(self, 'connected_device_name', '?'))
            def _on_fail():
                self.progress_bar.set(0)
                self._transfer_progress = 0
                self.transfer_queue_items = []
                self._refresh_queue_ui()
                self._update_file_labels("No file selected", "—", "—", "Failed")
                self.selected_file = None
                self.is_grabbing = self.was_grabbing = False
                self.after(2000, lambda: self.update_status("System Ready...", "#94A3B8"))
            self.after(0, _on_fail)

    def _clear_done_queue(self):
        self.transfer_queue_items = [
            i for i in self.transfer_queue_items if i.get("status") != "Done"
        ]
        self._refresh_queue_ui()

    # ==========================================
    # FILE TRANSFER — RECEIVER (handle_client)
    # ==========================================

    def handle_client(self, client):
        try:
            size_data = client.recv(4)
            if not size_data:
                return
            size        = struct.unpack('!I', size_data)[0]
            header_data = client.recv(size).decode()
            header      = json.loads(header_data)

            if header.get("type") == "COMMAND":
                self._dispatch_command(header, client)
            else:
                self._receive_file(header, client)

            client.close()
        except Exception:
            pass

    def _dispatch_command(self, header, client):
        cmd    = header.get("cmd")
        sender = header.get("sender")

        if cmd == "PING":
            try:
                client.send(b'\x01')
            except Exception:
                pass

        elif cmd == "PARTNER_OFFLINE":
            self.after(0, self._on_partner_offline)

        elif cmd == "CONNECTION_REQUEST":
            sender_ip   = header.get("sender_ip")
            sender_port = header.get("sender_port")
            if sender_ip and sender_port and not self.is_connected:
                self.connected_device_info = {
                    'type': 'WIFI',
                    'ip':   sender_ip,
                    'port': sender_port,
                }
                self.connected_device_name = sender
                self.is_connected = True
                self.audio.speak_urgent("Connected to partner")
                self._start_heartbeat()
                self.after(0, self.show_dashboard_screen)

        elif cmd == "STATUS_GRABBED":
            self.remote_has_file = True
            self.audio.speak("Partner has a file")
            self.after(0, lambda: self.update_status("Partner has a File", "#F59E0B"))
            self.after(0, lambda: self._add_log_event("GRAB", "#F59E0B",
                                                       "Partner has a File", "✊"))

        elif cmd == "REQUEST_FILE":
            if self.selected_file:
                threading.Thread(target=self.initiate_file_transfer, daemon=True).start()

        elif cmd == "TRANSFER_REJECTED":
            self.remote_has_file = False
            self.audio.speak("Partner refused the file")
            self.after(0, lambda: self.update_status("Refused!", "#EF4444"))
            self.after(0, lambda: self._add_log_event("CANCEL", "#EF4444",
                                                       "Partner refused the transfer", "👎"))
            self.selected_file = None
            self.is_grabbing   = False
            self.was_grabbing  = False
            self.after(0, lambda: self._update_file_labels("No file selected", "—", "—"))
            self.after(0, lambda: self.progress_bar.set(0))
            self.transfer_queue_items = []
            self.after(0, self._refresh_queue_ui)
            self.after(3000, lambda: self.update_status("System Ready...", "#94A3B8"))

    def _receive_file(self, header, client):
        filename = header['filename']
        filesize = header['filesize']
        offset   = header.get('offset', 0)
        save_dir  = os.path.join(os.path.expanduser('~'), 'Downloads')
        save_path = os.path.join(save_dir, filename)
        part_path = save_path + ".part"

        if offset > 0 and os.path.isfile(part_path) and os.path.getsize(part_path) == offset:
            file_mode = 'ab'
        else:
            file_mode = 'wb'
            offset    = 0

        q_item = {
            "name":     filename,
            "size":     filesize,
            "progress": int(offset / filesize * 100) if filesize > 0 else 0,
            "status":   "Receiving",
        }
        self.transfer_queue_items.append(q_item)
        self.after(0, self._refresh_queue_ui)

        received = offset
        CHUNK    = 262144
        with open(part_path, file_mode) as f:
            while received < filesize:
                data = client.recv(min(CHUNK, filesize - received))
                if not data:
                    break
                f.write(data)
                received += len(data)
                q_item["progress"] = int(received / filesize * 100) if filesize > 0 else 100
                self._transfer_progress = received / filesize if filesize > 0 else 1

        if received < filesize:
            q_item["status"] = "Failed"
            self._record_history("RECEIVED", filename, filesize, "Failed",
                                 header.get('sender', '?'))
            self.after(0, lambda: self.progress_bar.set(0))
            self.after(0, lambda: self.update_status(
                "Transfer Incomplete — will resume", "#F59E0B"))
            self.after(0, self._refresh_queue_ui)
            self.remote_has_file = False
            return

        try:
            if os.path.isfile(save_path):
                os.remove(save_path)
            os.rename(part_path, save_path)
        except Exception as e:
            print(f"[Rename] {e}")

        q_item["status"] = "Done"
        self.audio.speak_urgent("File Received")
        self.remote_has_file = False
        self._record_history("RECEIVED", filename, filesize, "Done",
                             header.get('sender', '?'))
        self.after(0, lambda: self.progress_bar.set(0))

        def _on_recv(fn=filename):
            self.update_status(f"Saved: {fn[:18]}", "#00D296")
            if self.is_connected:
                self._add_log_event("RECV", "#3B82F6",
                                    f"{fn[:22]} received & saved", "📥")
            self.transfer_queue_items = []
            self._refresh_queue_ui()

            # Show Receiver Toast ---
            if hasattr(self, 'show_modern_success_toast'):
                self.show_modern_success_toast(fn, action="Received")
            # -------------------------------------

            self.after(3000, lambda: self.update_status("System Ready...", "#94A3B8"))
        self.after(0, _on_recv)

    # ==========================================
    # TCP / BT SERVERS
    # ==========================================

    def start_wifi_server(self):
        def _server():
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(('0.0.0.0', self.PORT))
                s.listen(5)
                while True:
                    c, _ = s.accept()
                    threading.Thread(target=self.handle_client, args=(c,), daemon=True).start()
            except Exception:
                pass
        threading.Thread(target=_server, daemon=True).start()

    def start_bluetooth_server(self):
        def _bt_server():
            try:
                import bluetooth
                s = bluetooth.BluetoothSocket(bluetooth.RFCOMM)
                s.bind(("", 4))
                s.listen(1)
                bluetooth.advertise_service(
                    s, "GestureShare",
                    service_classes=[bluetooth.SERIAL_PORT_CLASS],
                    profiles=[bluetooth.SERIAL_PORT_PROFILE])
                while True:
                    c, _ = s.accept()
                    threading.Thread(target=self.handle_client, args=(c,), daemon=True).start()
            except Exception as e:
                print(f"BT Server Error: {e}")
        threading.Thread(target=_bt_server, daemon=True).start()

    # ==========================================
    # UDP DISCOVERY
    # ==========================================

    def start_wifi_discovery_broadcast(self):
        def broadcast():
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            local_ip = self.get_local_ip()
            msg_base = {'device_name': self.device_name, 'ip': local_ip, 'port': self.PORT}
            while self._broadcast_active:
                try:
                    msg_base['mode'] = self.connection_mode
                    s.sendto(json.dumps(msg_base).encode(), ('<broadcast>', self.BROADCAST_PORT))
                except Exception:
                    pass
                time.sleep(2)
            try:
                s.close()
            except Exception:
                pass
        threading.Thread(target=broadcast, daemon=True).start()

    def start_wifi_discovery_listener(self):
        def listen():
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(('', self.BROADCAST_PORT))
            except Exception:
                return
            while True:
                try:
                    data, _ = s.recvfrom(1024)
                    info = json.loads(data.decode())
                    if (info['device_name'] != self.device_name and
                            info.get('mode') == self.connection_mode):
                        self.devices[info['device_name']] = {
                            'ip': info['ip'], 'port': info['port']}
                except Exception:
                    pass
        threading.Thread(target=listen, daemon=True).start()

    # ==========================================
    # HEARTBEAT & RECONNECT
    # ==========================================

    def _start_heartbeat(self):
        self._heartbeat_active  = True
        self._missed_heartbeats = 0
        threading.Thread(target=self._heartbeat_loop, daemon=True).start()

    def _stop_heartbeat(self):
        self._heartbeat_active = False

    def _heartbeat_loop(self):
        while self._heartbeat_active and self.is_connected:
            time.sleep(self.HEARTBEAT_INTERVAL)
            if not self._heartbeat_active:
                break
            ok = self._send_heartbeat_ping()
            if not ok:
                self._missed_heartbeats += 1
                print(f"[Heartbeat] missed #{self._missed_heartbeats}")
            else:
                self._missed_heartbeats = 0
            if self._missed_heartbeats >= self.HEARTBEAT_TIMEOUT:
                print("[Heartbeat] Partner unreachable — triggering reconnect")
                self.after(0, self._on_partner_lost)
                break

    def _send_heartbeat_ping(self) -> bool:
        try:
            s = self.get_socket()
            if not s:
                return False
            data = json.dumps({"type": "COMMAND", "cmd": "PING",
                               "sender": self.device_name}).encode()
            s.send(struct.pack('!I', len(data)))
            s.send(data)
            s.settimeout(3)
            ack = s.recv(1)
            s.close()
            return ack == b'\x01'
        except Exception:
            return False

    def _on_partner_lost(self):
        if not self.is_connected:
            return
        self._stop_heartbeat()
        self.after(5000, self._notify_partner_disconnected)

    def _notify_partner_disconnected(self):
        if not self.is_connected:
            return
        import customtkinter as ctk
        self.audio.speak_urgent("Partner disconnected")
        p = self.T()
        try:
            banner = ctk.CTkFrame(self, fg_color=p["ACCENT_R"], corner_radius=8)
            banner.place(relx=0.5, rely=0.0, anchor="n", y=60, relwidth=0.55)
            ctk.CTkLabel(
                banner,
                text="⚠  Partner disconnected — attempting to reconnect…",
                font=("Space Mono", 12, "bold"), text_color="#FFFFFF"
            ).pack(pady=10, padx=14)
            self._add_log_event("CONN", p["ACCENT_R"], "Partner disconnected", "⚠")
            self._attempt_reconnect(banner, attempts=0)
        except Exception:
            pass

    def _on_partner_offline(self):
        if not self.is_connected:
            return
        import customtkinter as ctk
        self._stop_heartbeat()
        self.audio.speak_urgent("Partner disconnected")
        p = self.T()
        try:
            self._add_log_event("CONN", p["ACCENT_R"], "Partner disconnected", "⚠")
            banner = ctk.CTkFrame(self, fg_color=p["ACCENT_R"], corner_radius=8)
            banner.place(relx=0.5, rely=0.0, anchor="n", y=60, relwidth=0.55)
            ctk.CTkLabel(
                banner,
                text="⚠  Partner has disconnected from the session",
                font=("Space Mono", 12, "bold"), text_color="#FFFFFF"
            ).pack(pady=10, padx=14)
            self.after(4000, lambda: self._return_to_selection_after_disconnect(banner))
        except Exception:
            pass

    def _return_to_selection_after_disconnect(self, banner):
        try:
            banner.destroy()
        except Exception:
            pass
        self.is_connected = False
        self.show_mode_selection_screen()

    def _attempt_reconnect(self, banner, attempts: int):
        MAX = 5
        if not self.is_connected:
            return
        if attempts >= MAX:
            try:
                banner.destroy()
            except Exception:
                pass
            self.is_connected = False
            from tkinter import messagebox
            messagebox.showwarning(
                "Disconnected",
                "Could not reconnect to partner.\nReturning to device selection."
            )
            self.show_mode_selection_screen()
            return
        s = self.get_socket()
        if s:
            s.close()
            try:
                banner.destroy()
            except Exception:
                pass
            p = self.T()
            self._add_log_event("CONN", p["ACCENT_G"], "Reconnected to partner ✓", "🔗")
            self.audio.speak("Connected to partner")
            self._start_heartbeat()
        else:
            delay = min(2000 * (attempts + 1), 10000)
            self.after(delay, lambda: self._attempt_reconnect(banner, attempts + 1))

    # ==========================================
    # TRANSFER HISTORY
    # ==========================================

    def _load_history(self) -> list:
        try:
            if os.path.isfile(self._history_file):
                with open(self._history_file, "r") as f:
                    return json.load(f)
        except Exception:
            pass
        return []

    def _save_history(self):
        try:
            with open(self._history_file, "w") as f:
                json.dump(self.transfer_history[-200:], f, indent=2)
        except Exception as e:
            print(f"[History] Save error: {e}")

    def _record_history(self, direction: str, filename: str,
                        filesize: int, status: str, partner: str):
        record = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "direction": direction,
            "filename":  filename,
            "filesize":  filesize,
            "status":    status,
            "partner":   partner,
        }
        self.transfer_history.append(record)
        threading.Thread(target=self._save_history, daemon=True).start()

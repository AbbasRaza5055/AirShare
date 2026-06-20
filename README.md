# AirShare: Touchless Local File Transfer Ecosystem

AirShare is a next-generation, offline desktop application that transforms digital collaboration. It allows users to seamlessly discover local devices and transfer files entirely through natural hand gestures, eliminating the need for physical interaction with a keyboard or mouse.

## 🚀 Key Features

* **Touchless Interaction:** Transfer files using natural hand gestures (Grab, Release, Cancel, Browse).
* **Real-Time Computer Vision:** Utilizes OpenCV and Google MediaPipe to map a 21-point 3D skeletal mesh of the hand, calculating precise finger states.
* **100% Offline & Failsafe Networking:** * Zero-configuration peer discovery via **UDP broadcasting**.
    * Secure, error-free file byte transmission over **TCP sockets**.
    * **Bluetooth Fallback:** An automated heartbeat monitor reroutes active transfers over an ad-hoc Bluetooth Personal Area Network (PAN) if the Wi-Fi router crashes, ensuring zero file corruption.
* **Multimodal Feedback Loop:** * Modern, high-contrast dark/light UI built with CustomTkinter.
    * Real-time floating progress bars.
    * Borderless, transparent native OS "Toast" notifications.
    * Asynchronous priority voice queue using neural voices (edge-tts) or offline fallbacks (pyttsx3).
* **Decoupled Mixin Architecture:** A modular Python backend (NetworkMixin, GestureMixin, DashboardMixin) that utilizes multi-threading to bypass the Python Global Interpreter Lock (GIL), ensuring a stable 30 FPS vision pipeline.
* **Standalone Deployment:** Compiled into a single, executable file using PyInstaller for seamless cross-platform distribution.

## 🛠️ Technology Stack

* **Language:** Python (3.10+)
* **Computer Vision:** Google MediaPipe, OpenCV
* **Networking:** Native Python Socket API (TCP/UDP), Bluetooth PAN
* **User Interface:** CustomTkinter, PyAutoGUI (for mouse emulation)
* **Audio Subsystem:** Edge-TTS, Pyttsx3, Pygame (pygame.mixer)
* **Deployment:** PyInstaller

## ⚙️ Installation & Usage

*(Provide instructions on how someone can clone, install dependencies, and run project)*

1.  **Clone the repository:**
    ```bash
    git clone [https://github.com/AbbasRaza5055/AirShare.git](https://github.com/AbbasRaza5055/AirShare.git)
    cd AirShare
    ```

2.  **Install dependencies:**
    ```bash
    pip install -r requirements.txt
    ```
    *(Note: Ensure you generate a `requirements.txt` file containing your libraries: `opencv-python`, `mediapipe`, `customtkinter`, `pyautogui`, etc.)*

3.  **Run the application:**
4.  
    ```bash
    python main.py
    ```

## 🖐️ Gesture Controls Guide

* **Browse (Index & Middle Finger Up):** Move the cursor.
* **Click (Pinch Index & Middle Finger):** Emulates a left mouse click.
* **Grab (Fist):** Select a file for transfer.
* **Release (Thumbs Up):** Initiate file transfer to the connected peer.
* **Cancel (Thumbs Down):** Cancel an active transfer or selection.

## 📊 System Architecture

AirShare utilizes a multi-threaded Mixin pattern to decouple UI rendering from heavy background operations:

* **`GestureMixin`:** Manages the webcam frame capture loop and MediaPipe coordinate extraction.
* **`NetworkMixin`:** Handles UDP broadcast discovery, TCP socket streaming, and the Bluetooth fallback engine.
* **`DashboardMixin`:** Controls the CustomTkinter visual interface and progress overlays.
* **`audio.py`:** Manages the priority-queued asynchronous text-to-speech feedback.

## 👨‍💻 Developer

* **Abbas Raza** - *BS Computer Science, Government College No. 1, Dera Ismail Khan*

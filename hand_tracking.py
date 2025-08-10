import cv2
import mediapipe as mp
import time
import subprocess
import threading
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
from comtypes import CLSCTX_ALL
import numpy as np
from tkinter import Tk, Label, Button
from PIL import Image, ImageTk

# ---------- Audio Control Setup ----------
devices = AudioUtilities.GetSpeakers()
interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
volume = interface.QueryInterface(IAudioEndpointVolume)

def gradually_change_volume(target_level, step=0.05, delay=0.05):
    current = volume.GetMasterVolumeLevelScalar()
    while abs(current - target_level) > 0.01:
        if current < target_level:
            current = min(current + step, target_level)
        else:
            current = max(current - step, target_level)
        volume.SetMasterVolumeLevelScalar(current, None)
        time.sleep(delay)

# ---------- MediaPipe Setup ----------
mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils
hands = mp_hands.Hands(max_num_hands=1, min_detection_confidence=0.7)

# ---------- Cooldown ----------
last_trigger_time = 0
cooldown_seconds = 2

# ---------- Helper ----------
def is_finger_up(tip, pip):
    return tip.y < pip.y

# ---------- Gesture Processing ----------
def process_frame():
    global last_trigger_time
    success, frame = cap.read()
    if not success:
        return None

    frame = cv2.flip(frame, 1)
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = hands.process(rgb)

    current_time = time.time()
    can_trigger = (current_time - last_trigger_time) > cooldown_seconds

    if results.multi_hand_landmarks and results.multi_handedness:
        for hand_landmarks in results.multi_hand_landmarks:
            mp_drawing.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)
            landmarks = hand_landmarks.landmark

            thumb_tip = landmarks[4]
            index_tip = landmarks[8]
            index_pip = landmarks[6]
            middle_tip = landmarks[12]
            middle_pip = landmarks[10]
            ring_tip = landmarks[16]
            ring_pip = landmarks[14]
            pinky_tip = landmarks[20]
            pinky_pip = landmarks[18]

            index_up = is_finger_up(index_tip, index_pip)
            middle_up = is_finger_up(middle_tip, middle_pip)
            ring_up = is_finger_up(ring_tip, ring_pip)
            pinky_up = is_finger_up(pinky_tip, pinky_pip)

            # ✊ Fist
            if not index_up and not middle_up and not ring_up and not pinky_up:
                cv2.putText(frame, '✊ Fist - Volume Down', (50, 50),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 100, 255), 2)
                if can_trigger:
                    threading.Thread(target=gradually_change_volume, args=(0.0,), daemon=True).start()
                    last_trigger_time = current_time

            # 👋 Open Palm
            elif index_up and middle_up and ring_up and pinky_up:
                cv2.putText(frame, '👋 Open Palm - Volume Up', (50, 100),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 0), 2)
                if can_trigger:
                    threading.Thread(target=gradually_change_volume, args=(1.0,), daemon=True).start()
                    last_trigger_time = current_time

            # 👌 OK Sign
            distance_thumb_index = abs(thumb_tip.x - index_tip.x) + abs(thumb_tip.y - index_tip.y)
            if distance_thumb_index < 0.05:
                cv2.putText(frame, '👌 OK Sign - Control Panel', (50, 150),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
                if can_trigger:
                    subprocess.Popen("control", shell=True)
                    last_trigger_time = current_time

    return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

# ---------- Tkinter GUI ----------
def update_frame():
    frame = process_frame()
    if frame is not None:
        img = Image.fromarray(frame)
        imgtk = ImageTk.PhotoImage(image=img)
        lbl_video.imgtk = imgtk
        lbl_video.configure(image=imgtk)
    if running:
        root.after(10, update_frame)

def start_camera():
    global cap, running
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    running = True
    update_frame()

def stop_camera():
    global running
    running = False
    cap.release()
    lbl_video.configure(image='')

# ---------- Create Tkinter Window ----------
root = Tk()
root.title("Hand Gesture Control")
root.geometry("700x550")

lbl_video = Label(root)
lbl_video.pack()

btn_start = Button(root, text="Start Camera", command=start_camera, width=20, height=2)
btn_start.pack(pady=5)

btn_stop = Button(root, text="Stop Camera", command=stop_camera, width=20, height=2)
btn_stop.pack(pady=5)

btn_exit = Button(root, text="Exit", command=root.destroy, width=20, height=2)
btn_exit.pack(pady=5)

running = False
root.mainloop()

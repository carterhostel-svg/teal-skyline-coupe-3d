"""Phone-camera "touchscreen": point with your index finger, pinch to click or drag.
Usage: python touch.py [camera_number]     Keys: r = recalibrate, q = quit"""
import sys
import cv2
import mediapipe as mp
import numpy as np
import pyautogui

pyautogui.PAUSE = 0
W, H = pyautogui.size()
cam = cv2.VideoCapture(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
if not cam.isOpened():
    sys.exit("Camera not found. Try: python touch.py 1")

corners, matrix, pos, down = [], None, None, False
hands = mp.solutions.hands.Hands(max_num_hands=1, min_detection_confidence=0.6,
                                 min_tracking_confidence=0.6)

def click(event, x, y, *_):
    global matrix
    if event == cv2.EVENT_LBUTTONDOWN and len(corners) < 4:
        corners.append((x, y))
        if len(corners) == 4:
            screen = np.float32([(0, 0), (W, 0), (W, H), (0, H)])
            matrix = cv2.getPerspectiveTransform(np.float32(corners), screen)

def release():
    global down
    if down:
        pyautogui.mouseUp()
        down = False

cv2.namedWindow("touch")
cv2.setMouseCallback("touch", click)
try:
    while True:
        ok, frame = cam.read()
        if not ok:
            break
        h, w = frame.shape[:2]
        found = hands.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)).multi_hand_landmarks
        if matrix is None:
            names = ["TOP-LEFT", "TOP-RIGHT", "BOTTOM-RIGHT", "BOTTOM-LEFT"]
            cv2.putText(frame, "Click screen corner: " + names[len(corners)], (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        elif found:
            p = [np.array((m.x * w, m.y * h)) for m in found[0].landmark]
            tip = cv2.perspectiveTransform(np.float32([[p[8]]]), matrix)[0][0]
            if -50 < tip[0] < W + 50 and -50 < tip[1] < H + 50:
                pos = tip if pos is None else pos * 0.6 + tip * 0.4
                pyautogui.moveTo(int(np.clip(pos[0], 2, W - 3)), int(np.clip(pos[1], 2, H - 3)))
                pinch = np.linalg.norm(p[4] - p[8]) / (np.linalg.norm(p[0] - p[9]) + 1e-6)
                if not down and pinch < 0.25:
                    pyautogui.mouseDown()
                    down = True
                elif down and pinch > 0.4:
                    release()
            else:
                release()
        else:
            release()
            pos = None
        for c in corners:
            cv2.circle(frame, c, 5, (0, 255, 0), -1)
        cv2.imshow("touch", frame)
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        if key == ord("r"):
            release()
            corners.clear()
            matrix = pos = None
finally:
    release()
    cam.release()
    cv2.destroyAllWindows()

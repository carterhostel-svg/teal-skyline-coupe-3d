"""Camera touch control. python touch.py [camera number or Wi-Fi video URL]   Keys: r = recalibrate, q = quit"""
import math, sys, threading, time
import cv2
import numpy as np

DICT = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)

def pattern(w, h, cols=4, rows=3):
    """White screen with 12 markers, plus each marker's corner positions."""
    img, pts = np.full((h, w), 255, np.uint8), {}
    s = min(w // (cols * 2), h // (rows * 2))
    for i in range(cols * rows):
        x = s // 2 + (i % cols) * (w - 2 * s) // (cols - 1)
        y = s // 2 + (i // cols) * (h - 2 * s) // (rows - 1)
        img[y:y+s, x:x+s] = cv2.aruco.generateImageMarker(DICT, i, s)
        pts[i] = np.float32([(x, y), (x+s, y), (x+s, y+s), (x, y+s)])
    return img, pts

def solve(gray, pts):
    """Camera-to-screen homography and median error in pixels, or None."""
    params = cv2.aruco.DetectorParameters()
    params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    found, ids, _ = cv2.aruco.ArucoDetector(DICT, params).detectMarkers(gray)
    if ids is None:
        return None
    pairs = [(c[0], pts[int(i)]) for c, i in zip(found, ids.ravel()) if int(i) in pts]
    if len(pairs) < 6:
        return None
    src, dst = (np.concatenate(p) for p in zip(*pairs))
    m, _ = cv2.findHomography(src, dst, cv2.RANSAC, 4.0)
    if m is None:
        return None
    err = np.linalg.norm(cv2.perspectiveTransform(src[None], m)[0] - dst, axis=1)
    return m, float(np.median(err))

class OneEuro:
    """Casiez et al. 2012: heavy smoothing when slow, low lag when fast."""
    def __init__(self, min_cutoff=1.0, beta=0.007):
        self.min_cutoff, self.beta, self.x = min_cutoff, beta, None

    @staticmethod
    def alpha(cutoff, dt):
        return 1 / (1 + 1 / (2 * math.pi * cutoff * dt))

    def __call__(self, x, t):
        if self.x is None:
            self.x, self.dx, self.t = x, np.zeros_like(x), t
            return x
        dt = max(t - self.t, 1e-3)
        self.dx += self.alpha(1.0, dt) * ((x - self.x) / dt - self.dx)
        cutoff = self.min_cutoff + self.beta * np.linalg.norm(self.dx)
        self.x = self.x + self.alpha(cutoff, dt) * (x - self.x)
        self.t = t
        return self.x

class Latest:
    """Reads a network stream in the background and keeps only the newest frame."""
    def __init__(self, cap):
        self.cap, self.frame, self.running = cap, None, True
        self.new = threading.Event()
        self.thread = threading.Thread(target=self.pump, daemon=True)
        self.thread.start()

    def pump(self):
        while self.running:
            ok, frame = self.cap.read()
            if not ok:
                break
            self.frame = frame
            self.new.set()

    def isOpened(self):
        return self.cap.isOpened()

    def read(self):
        if not self.new.wait(3):  # stream stalled or dropped
            return False, None
        self.new.clear()
        return True, self.frame

    def release(self):
        self.running = False
        self.thread.join(2)
        if not self.thread.is_alive():
            self.cap.release()

def open_camera(source):
    if "://" in source:
        return Latest(cv2.VideoCapture(source))
    cam = cv2.VideoCapture(int(source))
    cam.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    return cam

def calibrate(cam, w, h):
    img, pts = pattern(w, h)
    cv2.namedWindow("cal", cv2.WINDOW_NORMAL)
    cv2.setWindowProperty("cal", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    cv2.imshow("cal", img)
    best, start = None, None
    while start is None or time.time() - start < 2:
        if cv2.waitKey(30) & 0xFF == ord("q"):
            sys.exit()
        ok, frame = cam.read()
        if not ok:
            sys.exit("Camera stopped")
        r = solve(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), pts)
        if r:
            start = start or time.time()
            if best is None or r[1] < best[1]:
                best = r
    cv2.destroyWindow("cal")
    print(f"Calibrated, median fit error {best[1]:.1f} px")
    return best[0]

def main():
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()
    import mediapipe as mp
    import pyautogui
    pyautogui.PAUSE = 0
    w, h = pyautogui.size()
    cam = open_camera(sys.argv[1] if len(sys.argv) > 1 else "0")
    if not cam.isOpened():
        sys.exit("Camera not found. Check the number or URL.")
    hands = mp.solutions.hands.Hands(max_num_hands=1, model_complexity=1,
        min_detection_confidence=0.7, min_tracking_confidence=0.7)
    matrix, smooth = calibrate(cam, w, h), OneEuro()
    down, count, anchor = False, 0, None

    def release():
        nonlocal down, count, anchor
        if down:
            pyautogui.mouseUp()
        down, count, anchor = False, 0, None

    try:
        while True:
            ok, frame = cam.read()
            if not ok:
                break
            fh, fw = frame.shape[:2]
            found = hands.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)).multi_hand_landmarks
            tip = None
            if found:
                p = [np.array((m.x * fw, m.y * fh), np.float32) for m in found[0].landmark]
                tip = cv2.perspectiveTransform(p[8].reshape(1, 1, 2), matrix)[0, 0]
            if tip is not None and -50 < tip[0] < w + 50 and -50 < tip[1] < h + 50:
                pos = smooth(tip, time.time())
                pinch = np.linalg.norm(p[4] - p[8]) / (np.linalg.norm(p[0] - p[9]) + 1e-6)
                # hold still while the fingers close, so the click does not slide
                if pinch < 0.45 and anchor is None:
                    anchor = pos.copy()
                elif pinch >= 0.45 and not down:
                    anchor = None
                if anchor is not None and down and np.linalg.norm(pos - anchor) > 30:
                    anchor = None  # deliberate drag
                x, y = anchor if anchor is not None else pos
                pyautogui.moveTo(int(np.clip(x, 2, w - 3)), int(np.clip(y, 2, h - 3)))
                wants = pinch < (0.4 if down else 0.25)
                count = count + 1 if wants != down else 0
                if count >= 2:  # two frames in a row, to ignore flicker
                    down, count = wants, 0
                    (pyautogui.mouseDown if down else pyautogui.mouseUp)()
            else:
                release()
                smooth.x = None
            cv2.imshow("touch", cv2.resize(frame, (480, 480 * fh // fw)))
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            if key == ord("r"):
                release()
                matrix = calibrate(cam, w, h)
    finally:
        release()
        cam.release()
        cv2.destroyAllWindows()

if __name__ == "__main__":
    main()

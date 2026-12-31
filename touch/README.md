# Phone-camera touchscreen

## Phone
- Android 14+: plug in USB, open the USB notification, choose **Webcam** (if your phone offers it).
- Otherwise: install Iriun Webcam or DroidCam on phone and laptop and use USB mode.

## Wi-Fi instead of USB (Android)
Install the **IP Webcam** app, put phone and laptop on the same Wi-Fi, tap **Start server**, then:

    python touch.py http://PHONE_IP:8080/video

Use the address shown on the phone. Set 1280x720 in the app. Use a private network, since anyone on it may be able to view the stream. USB has less lag.

## Laptop (Python 3.9 to 3.12)
    pip install -r requirements.txt
    python touch.py 1
Try 0, 1 or 2 until you see the phone's picture.

## Use
1. Fix the phone so it sees the whole screen and your hand, without moving.
2. Calibration is automatic: keep hands away while the marker screen shows. Turn off mirroring and glare.
3. Point with your index finger. Pinch thumb and index to click; hold to drag.

Keys: r = recalibrate, q = quit. Emergency stop: push the real mouse into a screen corner.
Linux: use an X11 session (Wayland blocks mouse control).

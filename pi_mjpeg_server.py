"""
pi_mjpeg_server.py — Raspberry Pi Camera → MJPEG HTTP stream.

Serves the Pi camera as an MJPEG stream over HTTP so that remote machines
(e.g. FreeMoCap on Windows) can open the stream via OpenCV:

    cap = cv2.VideoCapture("http://<PI_IP>:8080/stream")

Also serves a simple status page at http://<PI_IP>:8080/

Requirements (already installed on both Pis):
    picamera2, Flask, Pillow

Usage:
    python3 pi_mjpeg_server.py [--port 8080] [--width 640] [--height 480] [--fps 30]
"""

import argparse
import io
import signal
import sys
import threading
import time

from flask import Flask, Response, render_template_string
from picamera2 import Picamera2

app = Flask(__name__)

# Globals
picam2 = None
frame_lock = threading.Lock()
latest_jpeg = None
frame_count = 0
start_time = None
running = True


def capture_loop(width, height, fps):
    """Continuously capture frames from the Pi camera."""
    global latest_jpeg, frame_count, start_time, running

    picam2_local = Picamera2()
    config = picam2_local.create_preview_configuration(
        main={"size": (width, height), "format": "RGB888"}
    )
    picam2_local.configure(config)
    picam2_local.start()
    print(f"[MJPEG] Camera started at {width}x{height}")

    start_time = time.time()
    interval = 1.0 / fps

    while running:
        t0 = time.perf_counter()
        frame = picam2_local.capture_array()

        # Encode as JPEG using PIL (no OpenCV needed on Pi)
        from PIL import Image
        img = Image.fromarray(frame)
        buf = io.BytesIO()
        img.save(buf, format='JPEG', quality=80)
        with frame_lock:
            latest_jpeg = buf.getvalue()
            frame_count += 1

        elapsed = time.perf_counter() - t0
        sleep_time = interval - elapsed
        if sleep_time > 0:
            time.sleep(sleep_time)

    picam2_local.stop()


def generate_mjpeg():
    """Yield MJPEG frames for the /stream endpoint."""
    while running:
        with frame_lock:
            if latest_jpeg is None:
                time.sleep(0.01)
                continue
            frame = latest_jpeg

        yield (
            b'--frame\r\n'
            b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n'
        )
        time.sleep(0.01)  # ~100 fps max to avoid flooding


@app.route('/stream')
def stream():
    return Response(
        generate_mjpeg(),
        mimetype='multipart/x-mixed-replace; boundary=frame'
    )


@app.route('/frame.jpg')
def single_frame():
    with frame_lock:
        if latest_jpeg is None:
            return "No frame yet", 503
        return Response(latest_jpeg, mimetype='image/jpeg')


@app.route('/status')
def status():
    elapsed = time.time() - start_time if start_time else 0
    fps = frame_count / elapsed if elapsed > 0 else 0
    return {
        "frames": frame_count,
        "elapsed_s": round(elapsed, 1),
        "fps": round(fps, 1),
        "status": "streaming" if running else "stopped",
    }


@app.route('/')
def index():
    import socket
    hostname = socket.gethostname()
    return render_template_string("""
    <html><head><title>{{ hostname }} Camera</title>
    <style>body{background:#111;color:#ccc;font-family:monospace;text-align:center;padding:20px}
    h2{color:#0f9}img{border:2px solid #333;border-radius:8px;max-width:90vw}</style></head>
    <body><h2>{{ hostname }} — Pi Camera MJPEG Stream</h2>
    <img src="/stream" /><br><br>
    <a href="/status" style="color:#0f9">Status JSON</a>
    </body></html>
    """, hostname=hostname)


def main():
    parser = argparse.ArgumentParser(description="Pi Camera MJPEG HTTP server")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    parser.add_argument("--fps", type=int, default=30)
    args = parser.parse_args()

    # Start capture thread
    cap_thread = threading.Thread(
        target=capture_loop,
        args=(args.width, args.height, args.fps),
        daemon=True,
    )
    cap_thread.start()

    print(f"[MJPEG] Serving on http://0.0.0.0:{args.port}/stream")
    print(f"[MJPEG] Open in browser or use: cv2.VideoCapture('http://<THIS_IP>:{args.port}/stream')")

    app.run(host='0.0.0.0', port=args.port, threaded=True)


if __name__ == "__main__":
    main()

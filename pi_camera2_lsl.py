"""
pi_camera2_lsl.py — Raspberry Pi 5 Camera 2 → LSL timestamp stream.

Identical to pi_camera_lsl.py but broadcasts as "PiCamera2" so both
cameras can be recorded and displayed simultaneously.

Run this on the SECOND Raspberry Pi (192.168.1.178).

Requirements (install on the Pi):
    sudo apt install -y python3-picamera2 python3-libcamera
    pip install pylsl

Usage:
    python3 pi_camera2_lsl.py
"""

from picamera2 import Picamera2
import pylsl
import time
import signal
import sys

TARGET_FPS     = 30
FRAME_INTERVAL = 1.0 / TARGET_FPS
STREAM_NAME    = "PiCamera2"
STREAM_TYPE    = "Markers"
NUM_CHANNELS   = 2

running = True


def handle_sigint(sig, frame):
    global running
    print("\n[PiCamera2 LSL] Shutting down...")
    running = False


signal.signal(signal.SIGINT, handle_sigint)


def main():
    picam2 = Picamera2()
    config = picam2.create_preview_configuration(
        main={"size": (640, 480)}
    )
    picam2.configure(config)
    picam2.start()
    print("[PiCamera2 LSL] Camera started at 640x480.")

    info = pylsl.StreamInfo(
        name=STREAM_NAME,
        type=STREAM_TYPE,
        channel_count=NUM_CHANNELS,
        nominal_srate=TARGET_FPS,
        channel_format=pylsl.cf_double64,
        source_id="raspi5_cam2"
    )
    outlet = pylsl.StreamOutlet(info)
    print(f"[PiCamera2 LSL] LSL outlet '{STREAM_NAME}' created ({NUM_CHANNELS}ch @ {TARGET_FPS}Hz).")
    print("[PiCamera2 LSL] Streaming... Press Ctrl+C to stop.\n")

    frame_number = 0

    while running:
        loop_start = time.time()
        _ = picam2.capture_array()
        timestamp = time.time()
        frame_number += 1
        outlet.push_sample([timestamp, float(frame_number)])

        if frame_number % TARGET_FPS == 0:
            print(f"  Frame {frame_number:>7d}  |  timestamp {timestamp:.3f}")

        elapsed    = time.time() - loop_start
        sleep_time = FRAME_INTERVAL - elapsed
        if sleep_time > 0:
            time.sleep(sleep_time)

    picam2.stop()
    print(f"[PiCamera2 LSL] Stopped after {frame_number} frames.")


if __name__ == "__main__":
    main()

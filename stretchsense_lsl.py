"""
stretchsense_lsl.py — StretchSense gloves → LSL stream.

Receives VMC protocol (OSC) from the StretchSense XR Game companion app
and publishes finger/hand bone data to an LSL outlet named "StretchSense".

The StretchSense OpenXR layer + XR Game streams bone poses via the
Virtual Motion Capture (VMC) OSC protocol on UDP port 39539.

    /VMC/Ext/Bone/Pos  (str bone_name, f px, f py, f pz, f qx, f qy, f qz, f qw)

LSL stream: "StretchSense" | type "HandTracking" | 224 channels @ 60 Hz
  Channels (× 32 bones): <BoneName>_px/py/pz  (position, metres relative to wrist)
                          <BoneName>_qx/qy/qz/qw  (local rotation quaternion)

Requirements:
    pip install python-osc pylsl   (both already installed)

Usage:
    python stretchsense_lsl.py [--port 39539] [--rate 60]

    The StretchSense XR Game must be running with VMC OSC output enabled.
    In the XR Game settings, set the OSC destination to 127.0.0.1 : 39539.
"""

import argparse
import signal
import sys
import threading
import time

from pythonosc import dispatcher as osc_dispatcher
from pythonosc import osc_server
import pylsl

# ── Constants ─────────────────────────────────────────────────────────────────

VMC_PORT    = 39539
STREAM_NAME = "StretchSense"
STREAM_TYPE = "HandTracking"
TARGET_HZ   = 60.0

# Unity HumanBodyBones — wrists + 15 finger bones per hand (30 finger + 2 wrist = 32)
HAND_BONES = [
    # Left wrist + fingers
    "LeftHand",
    "LeftThumbProximal",      "LeftThumbIntermediate",      "LeftThumbDistal",
    "LeftIndexProximal",      "LeftIndexIntermediate",      "LeftIndexDistal",
    "LeftMiddleProximal",     "LeftMiddleIntermediate",     "LeftMiddleDistal",
    "LeftRingProximal",       "LeftRingIntermediate",       "LeftRingDistal",
    "LeftLittleProximal",     "LeftLittleIntermediate",     "LeftLittleDistal",
    # Right wrist + fingers
    "RightHand",
    "RightThumbProximal",     "RightThumbIntermediate",     "RightThumbDistal",
    "RightIndexProximal",     "RightIndexIntermediate",     "RightIndexDistal",
    "RightMiddleProximal",    "RightMiddleIntermediate",    "RightMiddleDistal",
    "RightRingProximal",      "RightRingIntermediate",      "RightRingDistal",
    "RightLittleProximal",    "RightLittleIntermediate",    "RightLittleDistal",
]

_FIELDS    = ("px", "py", "pz", "qx", "qy", "qz", "qw")
N_BONES    = len(HAND_BONES)
N_CHANNELS = N_BONES * len(_FIELDS)    # 32 × 7 = 224

_bone_idx  = {name: i for i, name in enumerate(HAND_BONES)}
_bone_data = [0.0] * N_CHANNELS        # flat buffer: [bone0_px, ..., bone31_qw]
_lock      = threading.Lock()

# ── Graceful shutdown ──────────────────────────────────────────────────────────

_running = True

def _sigint_handler(sig, frame):
    global _running
    print("\n[StretchSense LSL] Shutting down...")
    _running = False

signal.signal(signal.SIGINT,  _sigint_handler)
signal.signal(signal.SIGTERM, _sigint_handler)

# ── OSC handler ───────────────────────────────────────────────────────────────

def _handle_bone_pos(address, *args):
    """VMC /VMC/Ext/Bone/Pos → (str name, f px, py, pz, f qx, qy, qz, qw)"""
    if len(args) < 8:
        return
    name = args[0]
    idx  = _bone_idx.get(name)
    if idx is None:
        return
    base = idx * 7
    with _lock:
        _bone_data[base:base + 7] = args[1:8]

# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="StretchSense VMC → LSL bridge")
    parser.add_argument("--port", type=int,   default=VMC_PORT,
                        help=f"VMC OSC UDP port (default {VMC_PORT})")
    parser.add_argument("--rate", type=float, default=TARGET_HZ,
                        help=f"LSL push rate Hz (default {TARGET_HZ})")
    args = parser.parse_args()

    # ── Create LSL outlet ──────────────────────────────────────────────────────
    info = pylsl.StreamInfo(
        name           = STREAM_NAME,
        type           = STREAM_TYPE,
        channel_count  = N_CHANNELS,
        nominal_srate  = args.rate,
        channel_format = pylsl.cf_float32,
        source_id      = "stretchsense_vmc",
    )
    chns = info.desc().append_child("channels")
    for bone in HAND_BONES:
        for field in _FIELDS:
            ch = chns.append_child("channel")
            ch.append_child_value("label", f"{bone}_{field}")
            if field in ("px", "py", "pz"):
                ch.append_child_value("unit", "meters")
                ch.append_child_value("type", "Position")
            else:
                ch.append_child_value("unit", "normalized")
                ch.append_child_value("type", "Quaternion")

    outlet = pylsl.StreamOutlet(info)
    print(f"[StretchSense LSL] Outlet '{STREAM_NAME}' created  ({N_CHANNELS} ch @ {args.rate} Hz)")

    # ── Start OSC server ───────────────────────────────────────────────────────
    disp = osc_dispatcher.Dispatcher()
    disp.map("/VMC/Ext/Bone/Pos", _handle_bone_pos)

    server = osc_server.ThreadingOSCUDPServer(("0.0.0.0", args.port), disp)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()

    print(f"[StretchSense LSL] Listening for VMC OSC on UDP :{args.port}")
    print( "[StretchSense LSL] Make sure StretchSense XR Game is running")
    print(f"[StretchSense LSL] and VMC OSC output is set to 127.0.0.1 : {args.port}")
    print( "[StretchSense LSL] Press Ctrl+C to stop.\n")

    # ── Push loop ─────────────────────────────────────────────────────────────
    interval     = 1.0 / args.rate
    sample_count = 0
    last_report  = time.time()

    while _running:
        t0 = time.perf_counter()

        with _lock:
            sample = list(_bone_data)
        outlet.push_sample(sample, pylsl.local_clock())
        sample_count += 1

        now = time.time()
        if now - last_report >= 5.0:
            hz = sample_count / (now - last_report)
            print(f"  [StretchSense LSL] {sample_count:>6d} samples  {hz:5.1f} Hz")
            sample_count = 0
            last_report  = now

        elapsed = time.perf_counter() - t0
        time.sleep(max(0.0, interval - elapsed))

    server.shutdown()
    print("[StretchSense LSL] Stopped.")


if __name__ == "__main__":
    main()

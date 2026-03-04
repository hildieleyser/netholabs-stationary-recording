"""
check_streams.py — Discover all active LSL streams on the local network.
Run this to verify that every device (Kernel Flow2, Gazepoint, Audio, Pi Camera)
is visible before starting a LabRecorder session.
"""

import pylsl
import sys
import time


def main():
    print("=" * 60)
    print("  LSL Stream Checker")
    print("  Scanning the network for active streams...")
    print("=" * 60)

    # Resolve all streams, waiting up to 5 seconds
    streams = pylsl.resolve_streams(wait_time=5.0)

    if not streams:
        print("\n  [!] No LSL streams found.")
        print("      - Make sure all devices are powered on and streaming.")
        print("      - Check that Windows Firewall allows UDP port 16571.")
        print("      - Ensure all devices are on the same subnet.\n")
        sys.exit(1)

    print(f"\n  Found {len(streams)} stream(s):\n")
    print(f"  {'#':<4} {'Name':<25} {'Type':<15} {'Channels':<10} {'Rate (Hz)':<10} {'Host'}")
    print(f"  {'-'*4} {'-'*25} {'-'*15} {'-'*10} {'-'*10} {'-'*20}")

    for i, info in enumerate(streams, 1):
        print(
            f"  {i:<4} {info.name():<25} {info.type():<15} "
            f"{info.channel_count():<10} {info.nominal_srate():<10.1f} {info.hostname()}"
        )

    # Check for expected streams.
    # Audio entry is a tuple = either source counts as present.
    expected = [
        "PiCamera",
        ("AudioCapture", "Microphone"),   # AudioCapture.exe OR microphone_lsl.py
        "KernelFlow_Red",
        "KernelFlow_IR",
        "KernelFlow_Quality",
        "Gazepoint",
        "StretchSense",
    ]
    found_names = {info.name() for info in streams}

    print("\n" + "-" * 60)
    print("  Expected stream check:")
    missing = []
    for entry in expected:
        if isinstance(entry, tuple):
            label  = " or ".join(entry)
            ok     = any(any(e.lower() in f.lower() for f in found_names)
                         for e in entry)
        else:
            label  = entry
            ok     = any(entry.lower() in f.lower() for f in found_names)
        symbol = "[+]" if ok else "[!]"
        status = "OK" if ok else "MISSING"
        print(f"    {symbol} {label}: {status}")
        if not ok:
            missing.append(label)
    if missing:
        print(f"\n  WARNING: {len(missing)} expected stream(s) not found.")
        print("  See troubleshooting tips below.\n")
    else:
        print("\n  All expected streams found! Ready to record.\n")

    print("=" * 60)


if __name__ == "__main__":
    main()

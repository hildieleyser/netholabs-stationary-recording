@echo off
setlocal
set PY=C:\Users\chris\AppData\Local\Programs\Python\Python311\python.exe
set DIR=C:\Users\chris\LSL_Tools

echo ============================================================
echo   Netholabs LSL Multi-Device Launcher
echo ============================================================
echo.

:: ── 1. Ensure Kortex (Kernel Flow 2 service) is running ──────────────────────
echo [1/8] Checking Kortex (Kernel Flow 2)...
tasklist /FI "IMAGENAME eq Kortex.exe" 2>NUL | find /I "Kortex.exe" >NUL
if ERRORLEVEL 1 (
    echo       Kortex not running -- launching...
    start "" "C:\Program Files\Kortex\Kortex.exe"
    timeout /t 4 /nobreak >nul
) else (
    echo       Kortex already running.
)
echo.

:: ── 2. Gazepoint must be open before connecting ──────────────────────────────
echo [2/8] Gazepoint Control must be open and participant calibrated.
echo       Press any key when ready...
pause >nul
echo.

:: ── 3. Gazepoint GP3 -> LSL bridge ──────────────────────────────────────────
echo [3/8] Starting Gazepoint LSL bridge...
start "Gazepoint LSL" "%PY%" "%DIR%\gazepoint_lsl.py"
timeout /t 2 /nobreak >nul

:: ── 4. Kernel Flow 2 -> LSL bridge ──────────────────────────────────────────
echo [4/8] Starting Kernel Flow LSL bridge...
start "KernelFlow LSL" "%PY%" "%DIR%\kernel_flow_lsl.py"
timeout /t 3 /nobreak >nul

:: ── 5. Microphone (HyperX QuadCast S, device 1) ──────────────────────────────
echo [5/9] Starting microphone bridge (HyperX QuadCast S)...
start "Microphone LSL" "%PY%" "%DIR%\microphone_lsl.py" --device 1 --channels 1
timeout /t 2 /nobreak >nul

:: ── 6. StretchSense gloves -> LSL bridge ─────────────────────────────────────
echo [6/9] Starting StretchSense gloves LSL bridge (VMC OSC port 39539)...
echo       (Make sure StretchSense XR Game is already running)
start "StretchSense LSL" "%PY%" "%DIR%\stretchsense_lsl.py"
timeout /t 2 /nobreak >nul

:: ── 7. LabRecorder ───────────────────────────────────────────────────────────
echo [7/9] Starting LabRecorder...
start "" "%DIR%\LabRecorder\LabRecorder\LabRecorder.exe"
timeout /t 2 /nobreak >nul

:: ── 8. Stream check ──────────────────────────────────────────────────────────
echo [8/9] Checking LSL streams (waiting up to 5 s)...
echo.
"%PY%" "%DIR%\check_streams.py"
echo.

:: ── Launch live dashboard ────────────────────────────────────────────────────
echo [9/9] Launching live visualization dashboard...
echo (Close the dashboard window to stop; LabRecorder keeps recording.)
echo.
start "Live Dashboard" "%PY%" "%DIR%\live_dashboard.py"

echo.
echo ============================================================
echo   Pi Camera reminder:
echo   On the Raspberry Pi 5, run:
echo     python3 pi_camera_lsl.py
echo   It will appear automatically in LabRecorder once started.
echo ============================================================
echo.
echo Done. Press any key to close this window.
pause >nul
endlocal

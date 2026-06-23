"""
AquaCrop — ESP32 Serial Bridge
Reads sensor data from ESP32 over USB serial and POSTs to Flask API.

Run this SEPARATELY in a second terminal while the Flask app is running:
    python serial_bridge.py

ESP32 should send lines like:
    WATER:32.5,RAIN:0
    WATER:28.1,RAIN:1
"""
import serial
import serial.tools.list_ports
import requests
import time
import json
import sys
import logging

logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s [%(levelname)s] %(message)s')
log = logging.getLogger(__name__)

API_URL  = 'http://localhost:5000/api/sensor'
BAUDRATE = 115200
TIMEOUT  = 2


def find_esp32_port():
    """Auto-detect ESP32 COM port on Windows."""
    ports = serial.tools.list_ports.comports()
    for p in ports:
        desc = (p.description or '').lower()
        if any(x in desc for x in ['cp210', 'ch340', 'usb serial', 'uart', 'esp']):
            log.info(f"Found ESP32 on {p.device} — {p.description}")
            return p.device
    # Fallback: list all and pick first
    if ports:
        log.warning(f"Could not auto-detect ESP32. Using first port: {ports[0].device}")
        return ports[0].device
    return None


def parse_line(line: str) -> dict | None:
    """
    Parse ESP32 serial line.
    Expected format: WATER:32.5,RAIN:0
    Returns dict or None if invalid.
    """
    try:
        line = line.strip()
        if not line or ':' not in line:
            return None
        parts = {}
        for segment in line.split(','):
            if ':' in segment:
                k, v = segment.split(':', 1)
                parts[k.strip().upper()] = v.strip()

        water = float(parts.get('WATER', 0))
        rain  = parts.get('RAIN', '0').strip() in ('1', 'true', 'True', 'yes')
        return {'water_level': water, 'rain': rain}
    except Exception as e:
        log.debug(f"Parse error for '{line}': {e}")
        return None


def post_to_api(data: dict):
    try:
        resp = requests.post(API_URL, json=data, timeout=3)
        if resp.status_code == 200:
            log.info(f"Posted → water={data['water_level']}cm rain={data['rain']}")
        else:
            log.warning(f"API returned {resp.status_code}: {resp.text[:80]}")
    except requests.RequestException as e:
        log.error(f"Could not reach Flask app: {e}")


def run(port: str = None, demo_mode: bool = False):
    if demo_mode:
        log.info("Running in DEMO MODE — simulating ESP32 data")
        import math
        t = 0
        while True:
            water = round(30 + 20 * math.sin(t * 0.1), 1)
            rain  = (t % 40) < 10   # raining every 40 cycles
            post_to_api({'water_level': max(5, water), 'rain': rain})
            t += 1
            time.sleep(5)
        return

    port = port or find_esp32_port()
    if not port:
        log.error("No serial port found. Check USB connection.")
        log.info("Run with --demo to simulate without hardware.")
        sys.exit(1)

    log.info(f"Connecting to ESP32 on {port} at {BAUDRATE} baud...")
    while True:
        try:
            with serial.Serial(port, BAUDRATE, timeout=TIMEOUT) as ser:
                log.info(f"Connected to {port} ✓")
                while True:
                    raw = ser.readline().decode('utf-8', errors='ignore')
                    data = parse_line(raw)
                    if data:
                        post_to_api(data)
        except serial.SerialException as e:
            log.error(f"Serial error: {e}. Retrying in 5s...")
            time.sleep(5)
        except KeyboardInterrupt:
            log.info("Bridge stopped.")
            break


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='AquaCrop ESP32 Serial Bridge')
    parser.add_argument('--port',  help='COM port e.g. COM3 or /dev/ttyUSB0')
    parser.add_argument('--demo',  action='store_true', help='Simulate without hardware')
    args = parser.parse_args()
    run(port=args.port, demo_mode=args.demo)

import os
import time
import random
import argparse
from datetime import datetime, timezone
import requests

API_BASE_URL = "http://127.0.0.1:8000/api/v1"
LOGIN_URL = f"{API_BASE_URL}/auth/login/"
API_URL = f"{API_BASE_URL}/readings/"

# Initial baseline states for each seeded battery ID
BATTERY_PROFILES = {
    1: {
        "code": "BATT-DUROXO-001",
        "chemistry": "LiFePO4",
        "voltage": 51.4,
        "soc": 82.0,
        "temp": 29.5,
        "nominal_v": 51.2,
        "min_v": 42.5,
        "max_v": 54.4,
        "active_mode": "discharge",
    },
    2: {
        "code": "BATT-TAB-001",
        "chemistry": "Lead-Acid",
        "voltage": 47.2,
        "soc": 32.0,
        "temp": 28.0,
        "nominal_v": 48.0,
        "min_v": 41.0,
        "max_v": 57.5,
        "active_mode": "charge",
    },
}

LOW_SOC_THRESHOLD = 20.0   # Switch to charging when SOC <= 20%
HIGH_SOC_THRESHOLD = 95.0  # Switch to discharging when SOC >= 95%


def get_jwt_token(username, password):
    """Authenticate against Django JWT endpoint and return the Bearer access token."""
    if not username or not password:
        return None
    try:
        resp = requests.post(
            LOGIN_URL,
            json={"username": username, "password": password},
            timeout=5,
        )
        if resp.status_code == 200:
            print(f"[AUTH] Authenticated with Django API as '{username}'")
            return resp.json().get("access")
        print(f"[ERROR] Django API login failed (HTTP {resp.status_code}): {resp.text}")
    except requests.exceptions.RequestException as exc:
        print(f"[WARN] Could not reach Django API for login: {exc}")
    return None


def step_battery_state(state, mode="auto", inject_fault=False):
    """Update battery physics incrementally with optional auto charge/discharge cycling."""
    if mode == "auto":
        if state["active_mode"] == "discharge" and state["soc"] <= LOW_SOC_THRESHOLD:
            state["active_mode"] = "charge"
            print(f"\n>>> [AUTO-SWITCH] {state['code']} SOC hit {state['soc']}% (<= {LOW_SOC_THRESHOLD}%). Switching to CHARGE.\n")
        elif state["active_mode"] == "charge" and state["soc"] >= HIGH_SOC_THRESHOLD:
            state["active_mode"] = "discharge"
            print(f"\n>>> [AUTO-SWITCH] {state['code']} SOC hit {state['soc']}% (>= {HIGH_SOC_THRESHOLD}%). Switching to DISCHARGE.\n")
        effective_mode = state["active_mode"]
    else:
        effective_mode = mode

    if effective_mode == "discharge":
        current = round(random.uniform(-42.0, -12.0), 2)
        state["soc"] = max(5.0, round(state["soc"] - random.uniform(0.35, 0.75), 2))
        voltage = round(
            state["min_v"] + (state["max_v"] - state["min_v"]) * (state["soc"] / 100.0) + random.uniform(-0.15, 0.15),
            2,
        )
        state["temp"] = min(52.0, round(state["temp"] + random.uniform(0.05, 0.25), 2))
    elif effective_mode == "charge":
        current = round(random.uniform(18.0, 45.0), 2)
        state["soc"] = min(100.0, round(state["soc"] + random.uniform(0.45, 0.85), 2))
        voltage = round(
            state["min_v"] + (state["max_v"] - state["min_v"]) * (state["soc"] / 100.0) + random.uniform(0.15, 0.40),
            2,
        )
        state["temp"] = min(50.0, round(state["temp"] + random.uniform(0.05, 0.20), 2))
    else:  # idle
        current = round(random.uniform(-0.5, 0.5), 2)
        voltage = round(
            state["min_v"] + (state["max_v"] - state["min_v"]) * (state["soc"] / 100.0) + random.uniform(-0.05, 0.05),
            2,
        )
        state["temp"] = max(25.0, round(state["temp"] - random.uniform(0.05, 0.15), 2))

    state["voltage"] = voltage
    cell_delta = round(random.uniform(0.006, 0.024), 3)

    if inject_fault:
        fault_type = random.choice(["OVER_TEMP", "HIGH_CELL_DELTA", "UNDER_VOLTAGE"])
        temp_out = 58.5 if fault_type == "OVER_TEMP" else state["temp"]
        if fault_type == "HIGH_CELL_DELTA":
            cell_delta = 0.072
        voltage_out = 39.2 if fault_type == "UNDER_VOLTAGE" else voltage
    else:
        temp_out = state["temp"]
        voltage_out = voltage

    payload = {
        "battery": state["id"],
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "voltage_v": voltage_out,
        "current_a": current,
        "temperature_c": temp_out,
        "soc_percent": state["soc"],
        "cell_voltage_delta": cell_delta,
        "is_simulated": True,
    }
    return payload, effective_mode


def run_simulator(battery_id, interval, mode, fault_every, start_soc=None, api_user="admin", api_pass="admin123"):
    if battery_id not in BATTERY_PROFILES:
        print(f"Error: Battery ID {battery_id} not configured. Choose 1 or 2.")
        return

    state = BATTERY_PROFILES[battery_id].copy()
    state["id"] = battery_id

    if start_soc is not None:
        state["soc"] = max(0.0, min(100.0, start_soc))
        if state["soc"] <= LOW_SOC_THRESHOLD:
            state["active_mode"] = "charge"

    access_token = get_jwt_token(api_user, api_pass)
    tick = 0
    print(f"Starting BMS Telemetry Simulator for {state['code']} ({state['chemistry']})")
    print(f"Mode: {mode.upper()} | Starting SOC: {state['soc']}% | Interval: {interval}s | Fault every: {fault_every} ticks")
    print("Press Ctrl+C to stop.\n")

    try:
        while True:
            tick += 1
            inject_fault = (fault_every > 0) and (tick % fault_every == 0)
            payload, active_mode = step_battery_state(state, mode=mode, inject_fault=inject_fault)
            headers = {"Authorization": f"Bearer {access_token}"} if access_token else {}

            try:
                response = requests.post(API_URL, json=payload, headers=headers, timeout=5)
                if response.status_code == 401:
                    access_token = get_jwt_token(api_user, api_pass)
                    if access_token:
                        headers = {"Authorization": f"Bearer {access_token}"}
                        response = requests.post(API_URL, json=payload, headers=headers, timeout=5)

                if response.status_code == 201:
                    data = response.json()
                    flag = " [FAULT INJECTED]" if inject_fault else ""
                    state_tag = "CHG" if active_mode == "charge" else ("DIS" if active_mode == "discharge" else "IDL")
                    print(
                        f"[Tick {tick:03d}] [{state_tag}] {state['code']} | "
                        f"V: {float(data['voltage_v']):.2f}V | I: {float(data['current_a']):+.2f}A | "
                        f"P: {float(data['power_kw']):+.2f}kW | SOC: {float(data['soc_percent']):+.2f}% | "
                        f"T: {float(data['temperature_c']):.2f}°C | ΔCell: {float(data['cell_voltage_delta']):.3f}V{flag}"
                    )
                else:
                    print(f"[Tick {tick:03d}] HTTP {response.status_code}: {response.text}")
            except requests.exceptions.ConnectionError:
                print(f"[Tick {tick:03d}] Connection refused. Ensure 'python manage.py runserver' is running.")

            time.sleep(interval)

    except KeyboardInterrupt:
        print("\nSimulator stopped.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Configurable BMS Telemetry Data Simulator")
    parser.add_argument("--battery", type=int, default=1, help="Battery ID (1=Duroxo LiFePO4, 2=TAB Lead-Acid)")
    parser.add_argument("--interval", type=float, default=2.0, help="Seconds between readings (default: 2.0)")
    parser.add_argument("--mode", choices=["auto", "discharge", "charge", "idle"], default="auto", help="Operating state (default: auto)")
    parser.add_argument("--start-soc", type=float, default=None, help="Optional initial SOC percentage (e.g., 22.0 to test quick switch)")
    parser.add_argument("--fault-every", type=int, default=0, help="Inject a threshold breach every N ticks (default: 0)")
    parser.add_argument("--api-user", default=os.getenv("BMS_API_USER", "admin"), help="Django API username (default: admin)")
    parser.add_argument("--api-pass", default=os.getenv("BMS_API_PASS", "admin123"), help="Django API password (default: admin123)")

    args = parser.parse_args()
    run_simulator(
        args.battery,
        args.interval,
        args.mode,
        args.fault_every,
        args.start_soc,
        api_user=args.api_user,
        api_pass=args.api_pass,
    )
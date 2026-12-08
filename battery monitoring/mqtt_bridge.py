import os
import json
import time
import argparse
from datetime import datetime, timezone
import requests
import paho.mqtt.client as mqtt

# Django REST API endpoints
API_BASE_URL = "http://127.0.0.1:8000/api/v1"
LOGIN_ENDPOINT = f"{API_BASE_URL}/auth/login/"
READINGS_ENDPOINT = f"{API_BASE_URL}/readings/"
BATTERIES_ENDPOINT = f"{API_BASE_URL}/batteries/"

# Default MQTT Broker settings (override via CLI flags)
DEFAULT_BROKER_HOST = "127.0.0.1"
DEFAULT_BROKER_PORT = 1883
DEFAULT_TOPIC = "bms/+/telemetry"

# Optional scaling factors if your Modbus gateway publishes raw integers (set to 1.0 if already scaled)
SCALE_FACTORS = {
    "voltage_v": 1.0,           # e.g., set to 0.01 if Modbus sends 5135 for 51.35V
    "current_a": 1.0,           # e.g., set to 0.01 if Modbus sends -1840 for -18.40A
    "temperature_c": 1.0,       # e.g., set to 0.1 if Modbus sends 312 for 31.2°C
    "soc_percent": 1.0,
    "cell_voltage_delta": 1.0,  # e.g., set to 0.001 if Modbus sends 14mV as 14
}


class MqttToDjangoBridge:
    def __init__(
        self,
        broker_host,
        broker_port,
        topic,
        mqtt_user=None,
        mqtt_password=None,
        api_user=None,
        api_password=None,
    ):
        self.broker_host = broker_host
        self.broker_port = broker_port
        self.topic = topic
        self.api_user = api_user
        self.api_password = api_password
        self.access_token = None
        self.battery_map = {}  # Maps battery_code -> database ID (e.g., {"BATT-DUROXO-001": 1})

        # Initialize Paho MQTT v2 client (with fallback for v1)
        try:
            self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="bms_django_bridge")
        except AttributeError:
            self.client = mqtt.Client(client_id="bms_django_bridge")

        if mqtt_user and mqtt_password:
            self.client.username_pw_set(mqtt_user, mqtt_password)

        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.client.on_message = self.on_message

    def authenticate_api(self):
        """Authenticate against Django JWT endpoint and store the Bearer access token."""
        if not self.api_user or not self.api_password:
            return False

        try:
            resp = requests.post(
                LOGIN_ENDPOINT,
                json={"username": self.api_user, "password": self.api_password},
                timeout=5,
            )
            if resp.status_code == 200:
                self.access_token = resp.json().get("access")
                print(f"[AUTH] Authenticated with Django API as '{self.api_user}'")
                return True
            else:
                print(f"[ERROR] Django API login failed (HTTP {resp.status_code}): {resp.text}")
                self.access_token = None
                return False
        except requests.exceptions.RequestException as exc:
            print(f"[WARN] Could not reach Django API for login: {exc}")
            return False

    def _auth_headers(self):
        if self.access_token:
            return {"Authorization": f"Bearer {self.access_token}"}
        return {}

    def refresh_battery_map(self):
        """Fetch active battery_code -> ID mappings from the Django API."""
        try:
            resp = requests.get(BATTERIES_ENDPOINT, headers=self._auth_headers(), timeout=5)
            if resp.status_code == 401 and self.authenticate_api():
                resp = requests.get(BATTERIES_ENDPOINT, headers=self._auth_headers(), timeout=5)

            if resp.status_code == 200:
                data = resp.json()
                results = data.get("results", data) if isinstance(data, dict) else data
                self.battery_map = {item["battery_code"]: item["id"] for item in results}
                print(f"[SYNC] Loaded battery map from Django: {self.battery_map}")
            else:
                print(f"[WARN] Failed to load batteries (HTTP {resp.status_code})")
        except requests.exceptions.RequestException as exc:
            print(f"[WARN] Could not reach Django API to sync batteries: {exc}")

    def on_connect(self, client, userdata, flags, reason_code, properties=None):
        if reason_code == 0:
            print(f"[MQTT] Connected to broker {self.broker_host}:{self.broker_port}")
            client.subscribe(self.topic, qos=1)
            print(f"[MQTT] Subscribed to topic: '{self.topic}'")
        else:
            print(f"[MQTT] Connection failed with reason code: {reason_code}")

    def on_disconnect(self, client, userdata, disconnect_flags, reason_code, properties=None):
        print(f"[MQTT] Disconnected from broker (code={reason_code}). Reconnecting automatically...")

    def _extract_battery_id(self, topic_str, payload_dict):
        """Resolve battery ID from payload 'battery' / 'battery_code' or topic 'bms/<battery_code>/telemetry'."""
        if "battery" in payload_dict and isinstance(payload_dict["battery"], int):
            return payload_dict["battery"], str(payload_dict["battery"])

        battery_code = payload_dict.get("battery_code")
        if not battery_code:
            parts = topic_str.split("/")
            if len(parts) >= 2:
                battery_code = parts[1]

        if battery_code not in self.battery_map:
            self.refresh_battery_map()

        return self.battery_map.get(battery_code), battery_code

    def _normalize_payload(self, battery_id, raw_data):
        """Apply register scaling, attach UTC timestamp if missing, and mark is_simulated=False."""
        recorded_at = raw_data.get("recorded_at") or datetime.now(timezone.utc).isoformat()

        normalized = {
            "battery": battery_id,
            "recorded_at": recorded_at,
            "voltage_v": round(float(raw_data["voltage_v"]) * SCALE_FACTORS["voltage_v"], 2),
            "current_a": round(float(raw_data["current_a"]) * SCALE_FACTORS["current_a"], 2),
            "temperature_c": round(float(raw_data["temperature_c"]) * SCALE_FACTORS["temperature_c"], 2),
            "soc_percent": round(float(raw_data["soc_percent"]) * SCALE_FACTORS["soc_percent"], 2),
            "is_simulated": False,  # Marks record as live hardware/Modbus acquisition
        }

        if raw_data.get("cell_voltage_delta") is not None:
            normalized["cell_voltage_delta"] = round(
                float(raw_data["cell_voltage_delta"]) * SCALE_FACTORS["cell_voltage_delta"], 3
            )

        if raw_data.get("power_kw") is not None:
            normalized["power_kw"] = round(float(raw_data["power_kw"]), 2)

        return normalized

    def on_message(self, client, userdata, msg):
        topic = msg.topic
        try:
            raw_payload = json.loads(msg.payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            print(f"[ERROR] Invalid JSON on '{topic}': {exc}")
            return

        battery_id, battery_label = self._extract_battery_id(topic, raw_payload)
        if not battery_id:
            print(f"[WARN] Unknown battery '{battery_label}' on topic '{topic}'. Skipping message.")
            return

        try:
            api_payload = self._normalize_payload(battery_id, raw_payload)
        except (KeyError, ValueError, TypeError) as exc:
            print(f"[ERROR] Missing or invalid telemetry fields for '{battery_label}': {exc}")
            return

        try:
            response = requests.post(
                READINGS_ENDPOINT,
                json=api_payload,
                headers=self._auth_headers(),
                timeout=5,
            )
            # Re-authenticate automatically if the JWT access token expired
            if response.status_code == 401 and self.authenticate_api():
                response = requests.post(
                    READINGS_ENDPOINT,
                    json=api_payload,
                    headers=self._auth_headers(),
                    timeout=5,
                )

            if response.status_code == 201:
                saved = response.json()
                print(
                    f"[INGESTED] {battery_label} (ID {battery_id}) | "
                    f"V: {float(saved['voltage_v']):.2f}V | I: {float(saved['current_a']):+.2f}A | "
                    f"P: {float(saved['power_kw']):+.2f}kW | SOC: {float(saved['soc_percent']):.2f}% | "
                    f"T: {float(saved['temperature_c']):.2f}°C"
                )
            else:
                print(f"[API ERROR] HTTP {response.status_code} for '{battery_label}': {response.text}")
        except requests.exceptions.ConnectionError:
            print("[API ERROR] Django server unreachable at 127.0.0.1:8000. Ensure 'runserver' is running.")

    def start(self):
        self.authenticate_api()
        self.refresh_battery_map()
        print(f"Starting MQTT-to-Django Bridge -> {self.broker_host}:{self.broker_port}")
        self.client.connect(self.broker_host, self.broker_port, keepalive=60)
        try:
            self.client.loop_forever()
        except KeyboardInterrupt:
            print("\nStopping MQTT-to-Django Bridge...")
            self.client.disconnect()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="MQTT Subscriber Bridge to Django BMS REST API")
    parser.add_argument("--host", default=DEFAULT_BROKER_HOST, help="MQTT Broker IP/hostname (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=DEFAULT_BROKER_PORT, help="MQTT Broker port (default: 1883)")
    parser.add_argument("--topic", default=DEFAULT_TOPIC, help="MQTT subscription wildcard topic (default: bms/+/telemetry)")
    parser.add_argument("--user", default=None, help="Optional MQTT broker username")
    parser.add_argument("--password", default=None, help="Optional MQTT broker password")
    parser.add_argument("--api-user", default=os.getenv("BMS_API_USER", "admin"), help="Django API username (default: admin)")
    parser.add_argument("--api-pass", default=os.getenv("BMS_API_PASS", ""), help="Django API password")

    args = parser.parse_args()
    bridge = MqttToDjangoBridge(
        args.host,
        args.port,
        args.topic,
        mqtt_user=args.user,
        mqtt_password=args.password,
        api_user=args.api_user,
        api_password=args.api_pass,
    )
    bridge.start()
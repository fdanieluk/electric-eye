import json
import logging
import time
from dataclasses import dataclass

from mobilus_client.app import App
from mobilus_client.config import Config

log = logging.getLogger(__name__)


@dataclass
class BlindsClient:
    host: str
    login: str
    password: str

    def _call(self, commands: list[tuple[str, dict[str, str]]]) -> list[dict]:
        log.debug("Connecting to gateway at %s:%d", self.host, 8884)
        log.debug("Login: %s", self.login)
        log.debug("Commands: %s", commands)

        config = Config(
            gateway_host=self.host,
            user_login=self.login,
            user_password=self.password,
        )
        log.debug("Config: host=%s, port=%d, protocol=%s, timeout=%.1fs",
                   config.gateway_host, config.gateway_port,
                   config.gateway_protocol, config.timeout_period)

        app = App(config)
        t0 = time.monotonic()
        raw = app.call(commands)
        elapsed = time.monotonic() - t0

        log.debug("Raw response (%0.2fs): %s", elapsed, raw)
        return json.loads(raw) if raw else []

    def list_devices(self) -> list[dict]:
        return self._call([("devices_list", {})])

    def get_state(self) -> list[dict]:
        return self._call([("current_state", {})])

    def control(self, device_id: str, value: str) -> list[dict]:
        return self._call([("call_events", {"device_id": device_id, "value": value})])

    def control_many(self, device_ids: list[str], value: str) -> list[dict]:
        commands = [("call_events", {"device_id": did, "value": value}) for did in device_ids]
        log.debug("Batching %d commands in one connection", len(commands))
        return self._call(commands)


def parse_blind_value(raw: str) -> dict:
    """Parse a gateway value string into structured fields.

    Observed formats:
      "50%:100$"     → {position: 50, tilt: 100}   (type-7 tilt blind)
      "100%"         → {position: 100}              (shutter)
      "DOWN:0$"      → {direction: "DOWN", tilt: 0} (tilt blind fully down)
      "NO_CONNECTION"→ {offline: True}
    """
    if raw == "NO_CONNECTION":
        return {"offline": True}

    result: dict = {}
    pos_part = raw

    if ":" in raw:
        pos_part, tilt_part = raw.split(":", 1)
        if tilt_part.endswith("$"):
            result["tilt"] = int(tilt_part[:-1])

    if pos_part.endswith("%"):
        result["position"] = int(pos_part[:-1])
    elif pos_part in ("UP", "DOWN", "STOP"):
        result["direction"] = pos_part

    return result

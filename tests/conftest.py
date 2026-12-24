import sys
from pathlib import Path

import pytest

ADDON = Path(__file__).resolve().parent.parent / "max2mqtt"
sys.path.insert(0, str(ADDON))

import max2mqtt  # noqa: E402

ROOMS = {"aabb01": "Bath", "aabb02": "Living Room"}


@pytest.fixture
def addon_dir():
    return ADDON


@pytest.fixture
def bridge(monkeypatch, tmp_path):
    """The add-on module with two rooms; records MQTT publishes and scheduled sends."""
    m = max2mqtt
    monkeypatch.setattr(m, "DEVICES", dict(ROOMS))
    monkeypatch.setattr(m, "ADDR_BY_ROOM", {room: addr for addr, room in ROOMS.items()})
    monkeypatch.setattr(m, "_ack_events", {addr: m.threading.Event() for addr in ROOMS})
    monkeypatch.setattr(m, "CONFIG_PATH", str(tmp_path / "config_state.json"))
    monkeypatch.setattr(m, "_config", {})
    monkeypatch.setattr(m, "_last_desired", {})
    monkeypatch.setattr(m, "_pending_config", {})
    monkeypatch.setattr(m, "_last_tx", 0.0)
    m._load_config()

    m.published = {}
    m.scheduled = []
    monkeypatch.setattr(m, "mqtt_publish",
                        lambda topic, payload, retain=False: m.published.update({topic: payload}))
    monkeypatch.setattr(m, "_schedule", lambda key, delay, fn, *args: m.scheduled.append((key, args)))
    return m

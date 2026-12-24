from types import SimpleNamespace

import pytest
from paho.mqtt.packettypes import PacketTypes
from paho.mqtt.reasoncodes import ReasonCode

PREFIX = "SmartHome/climate"


def send(bridge, topic, payload):
    raw = payload if isinstance(payload, bytes) else payload.encode()
    bridge.on_message(None, None, SimpleNamespace(topic=topic, payload=raw))


@pytest.mark.parametrize("payload, mode, temp", [
    ("21.5", 1, 21.5),
    ("21.3", 1, 21.5),
    ("40", 1, 30.5),
    ("-5", 1, 4.5),
    ("auto", 0, 0.0),
    ("auto 20", 0, 20.0),
    ("off", 1, 17.0),
    ("heat", 3, 22.0),
])
def test_setpoint_commands(bridge, payload, mode, temp):
    send(bridge, f"{PREFIX}/Bath/target_temperature/set", payload)
    assert bridge.scheduled == [(("setpoint", "Bath"), ("Bath", mode, temp, payload == "auto"))]


def test_auto_does_not_publish_a_target(bridge):
    send(bridge, f"{PREFIX}/Bath/mode/set", "auto")
    assert f"{PREFIX}/Bath/target_temperature" not in bridge.published
    assert bridge.published[f"{PREFIX}/Bath/mode"] == "auto"


def test_heat_keeps_the_current_setpoint(bridge):
    bridge._last_desired["Bath"] = 19.5
    send(bridge, f"{PREFIX}/Bath/mode/set", "heat")
    assert bridge.scheduled[0][1] == ("Bath", 3, 19.5, False)


@pytest.mark.parametrize("setting", ["target_temperature", "mode", "eco_temperature",
                                     "window_open_duration"])
@pytest.mark.parametrize("payload", ["nan", "inf", "auto nan", "garbage", "", b"\xff"])
def test_invalid_payloads_are_ignored(bridge, setting, payload):
    send(bridge, f"{PREFIX}/Bath/{setting}/set", payload)
    assert bridge.scheduled == []
    assert bridge.published == {}


def test_handler_errors_do_not_escape(bridge, monkeypatch):
    def boom(*args):
        raise RuntimeError("boom")
    monkeypatch.setattr(bridge, "_handle_set_temperature", boom)
    send(bridge, f"{PREFIX}/Bath/mode/set", "auto")


def test_room_key_with_space(bridge):
    send(bridge, f"{PREFIX}/Living Room/target_temperature/set", "20")
    assert bridge.scheduled[0][0] == ("setpoint", "Living Room")


def test_config_is_stored_published_and_persisted(bridge):
    send(bridge, f"{PREFIX}/Bath/boost_duration/set", "22")  # snaps to a valid duration
    assert bridge.published[f"{PREFIX}/Bath/boost_duration"] == "20"
    assert bridge.published[f"{PREFIX}/Bath/boost_duration/status"] == "pending"
    bridge._config.clear()
    bridge._load_config()
    assert bridge._config["Bath"]["boost_duration"] == 20


@pytest.mark.parametrize("reason, subscribed", [("Success", True), ("Not authorized", False)])
def test_on_connect(bridge, reason, subscribed):
    topics = []
    client = SimpleNamespace(subscribe=topics.append)
    bridge.on_connect(client, None, None, ReasonCode(PacketTypes.CONNACK, reason), None)
    assert (f"{PREFIX}/Living Room/mode/set" in topics) is subscribed
    assert ("SmartHome/weekprofile/set" in topics) is subscribed

import time

import pytest


def test_build_frame(bridge, monkeypatch):
    monkeypatch.setattr(bridge, "next_counter", lambda: 1)
    frame = bridge.build_frame(0x40, "abcdef", "aabb01", bridge.encode_set_temperature(30.5, 1))
    assert frame == "0B010040ABCDEFAABB01007D"


def test_encode_config(bridge):
    cfg = bridge.FACTORY_CONFIG
    assert bridge.encode_config_temperatures(cfg).hex() == "2a223c09071803"
    assert bridge.encode_config_valve(cfg).hex() == "300cff00"


def test_encode_time(bridge, monkeypatch):
    now = time.struct_time((2026, 12, 24, 21, 34, 26, 3, 358, 0))
    monkeypatch.setattr(bridge.time, "localtime", lambda: now)
    assert bridge.encode_time_information().hex() == "1a1815e21a"


@pytest.mark.parametrize("payload, mode, valve, desired, actual, battery_low", [
    ("00322a00d7", "auto", 50, 21.0, 21.5, False),
    ("81002200c8", "off", 0, 17.0, 20.0, True),
    ("03502c", "heat", 80, 22.0, None, False),
])
def test_parse_state(bridge, payload, mode, valve, desired, actual, battery_low):
    assert bridge.parse_thermostat_state(payload) == {
        "mode": mode, "valve": valve, "desired_temp": desired,
        "actual_temp": actual, "battery_low": battery_low,
    }


def test_ack_updates_state(bridge):
    bridge.parse_cul_line("Z0E010002AABB01ABCDEF000100322A")
    assert bridge._ack_events["aabb01"].is_set()
    assert bridge.published["SmartHome/climate/Bath/valve"] == "50"


@pytest.mark.parametrize("line", ["", "Z", "Zxyz", "Z0102", "LOVF", "V 1.67"])
def test_odd_lines_are_ignored(bridge, line):
    bridge.parse_cul_line(line)
    assert bridge.published == {}


def test_week_profile_frames(bridge):
    short = [["06:00", 18.0], ["24:00", 21.0]]
    long = [[f"{h:02d}:00", 18.0] for h in range(1, 8)] + [["24:00", 21.0]]
    frames = bridge.build_week_profile_frames("Bath", {"default": short, "Sat": long})
    assert len(frames) == 8  # Sat needs a second telegram, the other days one
    # Sun: header 01, 18 °C until 06:00, then 21 °C until 24:00 as padding
    assert frames[2][22:] == "01" + "4848" + "5520" * 6


def test_time_request_replies_keep_the_tx_gap(bridge, monkeypatch):
    clock = [100.0]
    sent = []
    monkeypatch.setattr(bridge.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(bridge.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s))
    monkeypatch.setattr(bridge, "cul_send", lambda frame: sent.append(clock[0]) or True)
    for _ in range(2):
        bridge.parse_cul_line("Z0A010403AABB01ABCDEF00")
    assert len(sent) == 2
    assert sent[1] - sent[0] >= bridge.TX_SETTLE

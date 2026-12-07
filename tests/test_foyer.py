"""Foyer json+protobuf parser tests. No Home Assistant imports."""

import importlib.util
from pathlib import Path
import sys

_SPEC = importlib.util.spec_from_file_location(
    "nest_temps_foyer",
    Path(__file__).parents[1] / "custom_components" / "nest_temps" / "foyer.py",
)
foyer = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = foyer
_SPEC.loader.exec_module(foyer)

BEDROOM = "b914bac8-74fa-4dd3-a35b-7c3de3e7ce1e"
DEN = "885e805a-a4db-4ae0-87c8-4dab6c419aac"
NURSERY = "000b9371-2612-430f-b59d-6d34f774c405"


def _sensor(device_id: str, room: str) -> list:
    return [
        [device_id, ["nest-home-assistant-prod", f"DEVICE_{room.upper()}"]],
        None,
        None,
        room,
        None,
        "action.devices.types.SENSOR",
        ["action.devices.traits.TemperatureSetting", "action.devices.traits.EnergyStorage"],
        *([None] * 8),
        [room, "Temp Sensor", "Temperature Sensor", "Remote Comfort Sensor"],
        ["NEST", "Nest Temperature Sensor"],
    ]


def _home_graph(*devices: list) -> list:
    return [
        "1",
        [[None, None, None, None, None, None, list(devices)]],
    ]


def test_parse_home_graph_finds_nest_temperature_sensors():
    payload = _home_graph(
        _sensor(NURSERY, "Nursery"),
        [["speaker-id", ["cast", "x"]], None, None, "Den", None, "action.devices.types.SPEAKER"],
        _sensor(DEN, "Den"),
        _sensor(BEDROOM, "Bedroom"),
    )
    sensors = foyer.parse_home_graph(payload)
    assert [s.room for s in sensors] == ["Nursery", "Den", "Bedroom"]
    assert {s.device_id for s in sensors} == {NURSERY, DEN, BEDROOM}


def test_parse_traits_reads_celsius():
    payload = [
        [
            [
                [BEDROOM],
                [
                    ["temperatureSetting", [["ambientAirTemperatureC", [None, 21.7]]]],
                    ["deviceStatus", [["online", [None, None, None, 1]]]],
                    ["energyStorage", [["descriptiveCapacityRemaining", [None, None, "full"]]]],
                ],
            ]
        ]
    ]
    readings = foyer.parse_traits(payload)
    assert BEDROOM in readings
    assert readings[BEDROOM].temperature_c == 21.7
    assert readings[BEDROOM].online is True
    assert readings[BEDROOM].battery == 100


def test_parse_traits_converts_fahrenheit():
    payload = [[[[DEN], [["temperatureSetting", [["ambientAirTemperatureF", [None, 72]]]]]]]]
    readings = foyer.parse_traits(payload)
    assert readings[DEN].temperature_c == (72 - 32) * 5 / 9


def test_traits_request_shape():
    assert foyer.traits_request([BEDROOM, DEN]) == [[[BEDROOM], [DEN]]]

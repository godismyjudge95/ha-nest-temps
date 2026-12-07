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


def _object_sensor(device_id: str, room: str, temp_c: float = 21.7) -> dict:
    return {
        "id": {
            "device_id": device_id,
            "agent_info": {
                "api_project_id": "nest-home-assistant-prod",
                "unique_id": f"DEVICE_{room}",
            },
        },
        "display_name": room,
        "type": "action.devices.types.SENSOR",
        "hardware": {"manufacturer": "NEST", "model": "Nest Temperature Sensor"},
        "message30": [
            {
                "key": "temperatureSetting",
                "attributes": {"ambientAirTemperatureC": temp_c},
            },
            {
                "key": "energyStorage",
                "attributes": {"descriptiveCapacityRemaining": "full"},
            },
        ],
    }


def test_parse_home_graph_object_matches_sensor_type_without_model():
    payload = {
        "homes": [
            {
                "devices": [
                    {
                        "id": {"device_id": BEDROOM},
                        "display_name": "Bedroom",
                        "type": "action.devices.types.SENSOR",
                        "traits": ["action.devices.traits.TemperatureSetting"],
                    }
                ]
            }
        ]
    }
    sensors = foyer.parse_home_graph(payload)
    assert [s.device_id for s in sensors] == [BEDROOM]
    assert sensors[0].name == "Bedroom"


def test_parse_home_graph_object_finds_nest_temperature_sensors():
    payload = {
        "homes": [
            {
                "display_name": "Home",
                "spaces": [
                    {
                        "display_name": "Nursery",
                        "devices": [{"id": {"device_id": NURSERY}}],
                    },
                    {
                        "display_name": "Den",
                        "devices": [{"id": {"device_id": DEN}}],
                    },
                    {
                        "display_name": "Bedroom",
                        "devices": [{"id": {"device_id": BEDROOM}}],
                    },
                ],
                "devices": [
                    _object_sensor(NURSERY, "Nursery", 20.1),
                    {
                        "id": {"device_id": "speaker-id"},
                        "display_name": "Den speaker",
                        "type": "action.devices.types.SPEAKER",
                        "hardware": {"manufacturer": "Google", "model": "Nest Mini"},
                    },
                    _object_sensor(DEN, "Den", 21.0),
                    _object_sensor(BEDROOM, "Bedroom", 21.7),
                ],
            }
        ]
    }
    sensors = foyer.parse_home_graph(payload)
    assert [s.room for s in sensors] == ["Nursery", "Den", "Bedroom"]
    assert {s.device_id for s in sensors} == {NURSERY, DEN, BEDROOM}
    readings = foyer.parse_traits(payload)
    assert readings[BEDROOM].temperature_c == 21.7
    assert readings[BEDROOM].battery == 100


def test_protobuf_home_graph_roundtrip():
    from ghome_foyer_api.api_pb2 import HomeGraph
    from google.protobuf.json_format import MessageToDict

    graph = HomeGraph()
    home = graph.homes.add()
    home.display_name = "Home"
    space = home.spaces.add()
    space.display_name = "Bedroom"
    space.devices.add().id.device_id = BEDROOM
    device = home.devices.add()
    device.id.device_id = BEDROOM
    device.display_name = "Bedroom"
    device.type = "action.devices.types.SENSOR"
    device.hardware.manufacturer = "NEST"
    device.hardware.model = "Nest Temperature Sensor"
    device.attributes.fields["ambientAirTemperatureC"].number_value = 21.7
    payload = MessageToDict(graph, preserving_proto_field_name=True)
    sensors = foyer.parse_home_graph(payload)
    assert [s.device_id for s in sensors] == [BEDROOM]
    assert sensors[0].room == "Bedroom"
    assert foyer.parse_traits(payload)[BEDROOM].temperature_c == 21.7


def test_parse_home_graph_object_gethomegraphresponse_shape():
    payload = {
        "home": {
            "rooms": [
                {
                    "room_name": "Bedroom",
                    "devices": [{"device_info": {"device_id": BEDROOM}}],
                }
            ],
            "devices": [
                {
                    "device_info": {"device_id": BEDROOM},
                    "device_name": "Bedroom",
                    "device_type": "action.devices.types.SENSOR",
                    "hardware": {"manufacturer": "NEST", "model": "Nest Temperature Sensor"},
                    "attributes": {"ambientAirTemperatureF": 72},
                }
            ],
        }
    }
    sensors = foyer.parse_home_graph(payload)
    assert sensors[0].device_id == BEDROOM
    assert sensors[0].room == "Bedroom"
    reading = foyer.parse_traits(payload)[BEDROOM]
    assert reading.temperature_c == (72 - 32) * 5 / 9


def test_home_graph_request_unhides_kryptonite():
    body = foyer.home_graph_request()
    assert body[9] == [1, 2, 3, 4, 5]
    assert 2 in body[9]


def test_parse_home_graph_object_google_uuid():
    payload = {
        "homes": [
            {
                "devices": [
                    {
                        "id": {"googleUuid": BEDROOM},
                        "display_name": "Bedroom",
                        "type": "action.devices.types.SENSOR",
                    }
                ]
            }
        ]
    }
    sensors = foyer.parse_home_graph(payload)
    assert [s.device_id for s in sensors] == [BEDROOM]

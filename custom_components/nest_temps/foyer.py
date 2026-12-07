"""Parse Google Home Foyer json+protobuf payloads. No Home Assistant imports."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RoomSensor:
    """One Nest Temperature Sensor from GetHomeGraph."""

    device_id: str
    name: str
    room: str | None
    hardware_id: str | None = None


@dataclass(frozen=True)
class SensorReading:
    """Live values from GetTraits."""

    temperature_c: float | None = None
    battery: int | None = None
    online: bool | None = None


def _as_list(value: object) -> list:
    return value if isinstance(value, list) else []


def _named_pairs(node: object) -> list[tuple[str, object]]:
    """Collect [name, payload] pairs from a json+protobuf tree."""
    found: list[tuple[str, object]] = []
    if not isinstance(node, list) or not node:
        return found
    if isinstance(node[0], str):
        found.append((node[0], node[1] if len(node) > 1 else None))
    for item in node:
        if item is node:
            continue
        found.extend(_named_pairs(item))
    return found


def _proto_number(payload: object) -> float | None:
    if not isinstance(payload, list):
        return None
    for item in payload:
        if isinstance(item, bool):
            continue
        if isinstance(item, (int, float)):
            return float(item)
        if isinstance(item, list):
            nested = _proto_number(item)
            if nested is not None:
                return nested
    return None


def _proto_string(payload: object) -> str | None:
    if isinstance(payload, str):
        return payload
    if not isinstance(payload, list):
        return None
    for item in payload:
        if isinstance(item, str) and item:
            return item
        if isinstance(item, list):
            nested = _proto_string(item)
            if nested is not None:
                return nested
    return None


def _proto_bool(payload: object) -> bool | None:
    if isinstance(payload, bool):
        return payload
    if payload == 1:
        return True
    if payload == 0:
        return False
    if not isinstance(payload, list):
        return None
    for item in payload:
        if isinstance(item, bool):
            return item
        if item == 1:
            return True
        if item == 0:
            return False
        if isinstance(item, list):
            nested = _proto_bool(item)
            if nested is not None:
                return nested
    return None


def _device_id(device: list) -> str | None:
    header = device[0] if device else None
    if isinstance(header, str) and header:
        return header
    if isinstance(header, list) and header and isinstance(header[0], str):
        return header[0]
    return None


def _hardware_id(device: list) -> str | None:
    header = device[0] if device else None
    if not isinstance(header, list) or len(header) < 2:
        return None
    agent = header[1]
    if isinstance(agent, list) and len(agent) > 1 and isinstance(agent[1], str):
        return agent[1]
    return None


def _is_nest_temperature_sensor(device: list) -> bool:
    blob = str(device)
    if "Nest Temperature Sensor" not in blob:
        return False
    return "action.devices.types.SENSOR" in blob


def _device_name(device: list) -> str:
    room = device[3] if len(device) > 3 and isinstance(device[3], str) else None
    names: list[str] = []
    for _key, payload in _named_pairs(device):
        text = _proto_string(payload) if not isinstance(payload, str) else payload
        if text and text not in names:
            names.append(text)
    for candidate in names:
        if candidate in {"Temp Sensor", "Temperature Sensor", "Remote Comfort Sensor"}:
            continue
        if candidate.startswith("action.devices"):
            continue
        if candidate in {"NEST", "Nest Temperature Sensor"}:
            continue
        if room and candidate == room:
            return room
        if candidate and not candidate.startswith("DEVICE_"):
            return candidate
    return room or "Nest Temperature Sensor"


def parse_home_graph(payload: object) -> list[RoomSensor]:
    """Return Nest Temperature Sensors from a GetHomeGraph json+protobuf body."""
    devices = _find_device_list(payload)
    sensors: list[RoomSensor] = []
    for device in devices:
        if not isinstance(device, list) or not _is_nest_temperature_sensor(device):
            continue
        device_id = _device_id(device)
        if not device_id:
            continue
        room = device[3] if len(device) > 3 and isinstance(device[3], str) else None
        sensors.append(
            RoomSensor(
                device_id=device_id,
                name=_device_name(device),
                room=room,
                hardware_id=_hardware_id(device),
            )
        )
    return sensors


def _find_device_list(payload: object) -> list:
    """HomeGraph devices sit at [1][0][6] in the web json+protobuf encoding."""
    root = _as_list(payload)
    try:
        devices = root[1][0][6]
        if isinstance(devices, list) and devices and isinstance(devices[0], list):
            return devices
    except (IndexError, TypeError):
        pass
    return _walk_device_lists(payload)


def _walk_device_lists(node: object) -> list:
    if not isinstance(node, list):
        return []
    if node and isinstance(node[0], list) and _is_nest_temperature_sensor(node[0]):
        return node
    for item in node:
        found = _walk_device_lists(item)
        if found:
            return found
    return []


def parse_traits(payload: object) -> dict[str, SensorReading]:
    """Map device id -> reading from a GetTraits json+protobuf body."""
    readings: dict[str, SensorReading] = {}
    for device_id, traits in _iter_trait_devices(payload):
        readings[device_id] = _reading_from_traits(traits)
    return readings


def _iter_trait_devices(node: object) -> list[tuple[str, object]]:
    found: list[tuple[str, object]] = []
    if not isinstance(node, list):
        return found
    # Typical: [[[[device_id], [traits...]], ...]]
    if (
        len(node) >= 2
        and isinstance(node[0], list)
        and node[0]
        and isinstance(node[0][0], str)
        and len(node[0][0]) > 8
    ):
        found.append((node[0][0], node[1] if len(node) > 1 else None))
    elif (
        len(node) >= 1
        and isinstance(node[0], str)
        and len(node[0]) > 8
        and "-" in node[0]
        and len(node) > 1
    ):
        found.append((node[0], node[1]))
    for item in node:
        if item is node:
            continue
        found.extend(_iter_trait_devices(item))
    return found


def _reading_from_traits(traits: object) -> SensorReading:
    pairs = dict(_named_pairs(traits))
    temp = None
    for key in (
        "ambientAirTemperatureC",
        "thermostatTemperatureAmbient",
        "temperatureCelsius",
    ):
        if key in pairs:
            temp = _proto_number(pairs[key])
            if temp is not None:
                break
    if temp is None and "ambientAirTemperatureF" in pairs:
        f_val = _proto_number(pairs["ambientAirTemperatureF"])
        if f_val is not None:
            temp = (f_val - 32) * 5 / 9
    battery = None
    for key in ("capacityRemaining", "descriptiveCapacityRemaining"):
        if key not in pairs:
            continue
        raw = _proto_number(pairs[key])
        if raw is not None:
            battery = int(raw) if raw > 1 else int(raw * 100)
            break
        label = _proto_string(pairs[key])
        if label:
            battery = _battery_from_label(label)
            if battery is not None:
                break
    online = None
    if "online" in pairs:
        online = _proto_bool(pairs["online"])
    return SensorReading(temperature_c=temp, battery=battery, online=online)


def _battery_from_label(label: str) -> int | None:
    mapping = {
        "full": 100,
        "high": 75,
        "medium": 50,
        "low": 20,
        "criticallylow": 5,
        "critically_low": 5,
    }
    return mapping.get(label.lower().replace(" ", ""))


def traits_request(device_ids: list[str]) -> list:
    """json+protobuf body for GetTraits of the given devices."""
    return [[[device_id] for device_id in device_ids]]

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
    """Return Nest Temperature Sensors from a GetHomeGraph body."""
    if isinstance(payload, dict):
        return _parse_home_graph_object(payload)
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


def _homes_from_object(payload: dict) -> list[dict]:
    homes: list[dict] = []
    raw_homes = payload.get("homes")
    if isinstance(raw_homes, list):
        homes.extend(home for home in raw_homes if isinstance(home, dict))
    home = payload.get("home")
    if isinstance(home, dict):
        homes.append(home)
    unassigned = payload.get("unassigned_devices")
    if isinstance(unassigned, list) and unassigned:
        homes.append({"devices": unassigned})
    return homes


def merge_home_graphs(*payloads: dict) -> dict:
    """Combine HomeGraph and GetHomeGraphResponse dicts into one homes list."""
    homes: list[dict] = []
    for payload in payloads:
        homes.extend(_homes_from_object(payload))
    return {"homes": homes}


def _object_device_id(node: object) -> str | None:
    if not isinstance(node, dict):
        return None
    ident = node.get("id") or node.get("device_info")
    if isinstance(ident, dict):
        for key in ("device_id", "googleUuid", "google_uuid"):
            device_id = ident.get(key)
            if isinstance(device_id, str) and device_id:
                return device_id
        agent = ident.get("agent_info")
        if isinstance(agent, dict):
            unique_id = agent.get("unique_id")
            if isinstance(unique_id, str) and unique_id:
                return unique_id
    device_id = node.get("device_id")
    return device_id if isinstance(device_id, str) and device_id else None


def _object_hardware_id(device: dict) -> str | None:
    for key in ("id", "device_info", "message32"):
        node = device.get(key)
        if not isinstance(node, dict):
            continue
        agent = node.get("agent_info") if "agent_info" in node else node
        if isinstance(agent, dict):
            unique_id = agent.get("unique_id")
            if isinstance(unique_id, str) and unique_id:
                return unique_id
    return None


def _object_name_parts(device: dict) -> list[str]:
    parts: list[str] = []
    for key in ("display_name", "device_name"):
        value = device.get(key)
        if isinstance(value, str) and value:
            parts.append(value)
    names = device.get("names") or device.get("message18")
    if isinstance(names, dict):
        for key in ("name", "device_name", "string1"):
            value = names.get(key)
            if isinstance(value, str) and value:
                parts.append(value)
        for key in ("default_names", "nicknames", "string3", "string4"):
            for item in names.get(key) or []:
                if isinstance(item, str) and item:
                    parts.append(item)
    for item in device.get("default_names") or device.get("string16") or []:
        if isinstance(item, str) and item:
            parts.append(item)
    return parts


def _trait_strings(device: dict) -> list[str]:
    traits: list[str] = []
    for trait in device.get("traits") or []:
        if isinstance(trait, str) and trait:
            traits.append(trait)
        elif isinstance(trait, dict):
            name = trait.get("name")
            if isinstance(name, str) and name:
                traits.append(name)
    return traits


def _is_kr1_object(device: dict) -> bool:
    device_type = str(device.get("type") or device.get("device_type") or "")
    if "SMOKE" in device_type or "DETECTOR" in device_type:
        return False
    if "THERMOSTAT" in device_type:
        return False
    hardware = device.get("hardware") if isinstance(device.get("hardware"), dict) else {}
    manufacturer = str(hardware.get("manufacturer") or "")
    model = str(hardware.get("model") or "")
    names = " ".join(_object_name_parts(device))
    traits = " ".join(_trait_strings(device))
    blob = f"{model} {names} {traits} {manufacturer}".lower()
    if any(
        hint in blob
        for hint in (
            "nest temperature sensor",
            "remote comfort sensor",
            "temp sensor",
            "temperature sensor",
            "temperaturesetting",
        )
    ):
        return True
    return "SENSOR" in device_type


def _room_map(home: dict) -> dict[str, str]:
    mapping: dict[str, str] = {}
    spaces = list(home.get("spaces") or []) + list(home.get("rooms") or [])
    for space in spaces:
        if not isinstance(space, dict):
            continue
        name = space.get("display_name") or space.get("room_name")
        if not isinstance(name, str) or not name:
            continue
        for ref in space.get("devices") or []:
            if not isinstance(ref, dict):
                continue
            device_id = _object_device_id(ref) or _object_device_id(ref.get("device_info"))
            if device_id:
                mapping[device_id] = name
    return mapping


def _parse_home_graph_object(payload: dict) -> list[RoomSensor]:
    sensors: list[RoomSensor] = []
    seen: set[str] = set()
    for home in _homes_from_object(payload):
        rooms = _room_map(home)
        for device in home.get("devices") or []:
            if not isinstance(device, dict) or not _is_kr1_object(device):
                continue
            device_id = _object_device_id(device)
            if not device_id or device_id in seen:
                continue
            seen.add(device_id)
            name = (
                device.get("display_name")
                or device.get("device_name")
                or rooms.get(device_id)
                or "Nest Temperature Sensor"
            )
            sensors.append(
                RoomSensor(
                    device_id=device_id,
                    name=str(name),
                    room=rooms.get(device_id) or (str(name) if name else None),
                    hardware_id=_object_hardware_id(device),
                )
            )
    return sensors


def foyer_device_summaries(payload: object) -> list[str]:
    """Short type/model/name labels for logs. No tokens."""
    if not isinstance(payload, dict):
        return []
    summaries: list[str] = []
    for home in _homes_from_object(payload):
        for device in home.get("devices") or []:
            if not isinstance(device, dict):
                continue
            hardware = device.get("hardware") if isinstance(device.get("hardware"), dict) else {}
            device_type = str(device.get("type") or device.get("device_type") or "?")
            model = str(hardware.get("model") or "?")
            name = " ".join(_object_name_parts(device)[:2]) or "?"
            summaries.append(f"{device_type}/{model}/{name}")
    return summaries


def foyer_type_counts(payload: object) -> dict[str, int]:
    """Count device types for logs."""
    counts: dict[str, int] = {}
    for summary in foyer_device_summaries(payload):
        device_type = summary.split("/", 1)[0]
        counts[device_type] = counts.get(device_type, 0) + 1
    return counts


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
    """Map device id -> reading from GetTraits or a gRPC HomeGraph object."""
    if isinstance(payload, dict):
        return _parse_traits_object(payload)
    readings: dict[str, SensorReading] = {}
    for device_id, traits in _iter_trait_devices(payload):
        readings[device_id] = _reading_from_traits(traits)
    return readings


def _parse_traits_object(payload: dict) -> dict[str, SensorReading]:
    readings: dict[str, SensorReading] = {}
    for home in _homes_from_object(payload):
        for device in home.get("devices") or []:
            if not isinstance(device, dict) or not _is_kr1_object(device):
                continue
            device_id = _object_device_id(device)
            if not device_id:
                continue
            readings[device_id] = _reading_from_object(device)
    return readings


def _reading_from_object(device: dict) -> SensorReading:
    values: dict[str, object] = {}
    attributes = device.get("attributes")
    if isinstance(attributes, dict):
        values.update(attributes)
    for block in device.get("message30") or []:
        if not isinstance(block, dict):
            continue
        block_attrs = block.get("attributes")
        if isinstance(block_attrs, dict):
            values.update(block_attrs)
        for entry in block.get("state") or []:
            if isinstance(entry, dict) and isinstance(entry.get("key"), str):
                values[entry["key"]] = entry.get("value")
    for state in device.get("states") or []:
        if isinstance(state, dict) and isinstance(state.get("name"), str):
            values[state["name"]] = state.get("value")
    traits = device.get("traits")
    if isinstance(traits, list):
        for trait in traits:
            if isinstance(trait, dict):
                values.update(trait)
    return _reading_from_values(values)


def _reading_from_values(values: dict[str, object]) -> SensorReading:
    temp = None
    for key in (
        "ambientAirTemperatureC",
        "thermostatTemperatureAmbient",
        "temperatureCelsius",
    ):
        temp = _as_number(values.get(key))
        if temp is not None:
            break
    if temp is None:
        f_val = _as_number(values.get("ambientAirTemperatureF"))
        if f_val is not None:
            temp = (f_val - 32) * 5 / 9
    battery = None
    raw = _as_number(values.get("capacityRemaining"))
    if raw is not None:
        battery = int(raw) if raw > 1 else int(raw * 100)
    else:
        label = values.get("descriptiveCapacityRemaining")
        if isinstance(label, str):
            battery = _battery_from_label(label)
        else:
            battery = _battery_from_label(str(_as_string(label) or ""))
    online = _as_bool(values.get("online"))
    return SensorReading(temperature_c=temp, battery=battery, online=online)


def _as_number(value: object) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, dict):
        for key in ("number_value", "numberValue"):
            if key in value:
                return _as_number(value[key])
        for nested in value.values():
            number = _as_number(nested)
            if number is not None:
                return number
    if isinstance(value, list):
        for item in value:
            number = _as_number(item)
            if number is not None:
                return number
    return None


def _as_string(value: object) -> str | None:
    if isinstance(value, str) and value:
        return value
    if isinstance(value, dict):
        for key in ("string_value", "stringValue"):
            if key in value and isinstance(value[key], str):
                return value[key]
    return None


def _as_bool(value: object) -> bool | None:
    if isinstance(value, bool):
        return value
    if value in (0, 1):
        return bool(value)
    if isinstance(value, dict):
        for key in ("bool_value", "boolValue"):
            if key in value:
                return _as_bool(value[key])
    return None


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


def home_graph_request() -> list:
    """json+protobuf GetHomeGraph body that unhides Nest KR1 sensors.

    Field 10 is deviceTypesToUnhideArray. An empty request hides Kryptonite.
    Types: 1 TOPAZ, 2 KRYPTONITE (KR1), 3 ANTIGUA, 4 NEST_TAG, 5 NEST_HEATLINK.
    """
    body: list = [None] * 10
    body[9] = [1, 2, 3, 4, 5]
    return body

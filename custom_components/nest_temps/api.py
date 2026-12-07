"""Foyer client: gRPC GetHomeGraph, HTTP GetTraits fallback."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any, Protocol

from aiohttp import ClientError, ClientSession, ClientTimeout
from google.protobuf.json_format import MessageToDict
import grpc

from .const import FOYER_HOST, FOYER_HOST_FALLBACK, RPC_GET_HOME_GRAPH, RPC_GET_TRAITS
from .foyer import (
    RoomSensor,
    SensorReading,
    foyer_device_summaries,
    foyer_type_counts,
    home_graph_request,
    merge_home_graphs,
    parse_home_graph,
    parse_traits,
    traits_request,
)

_LOGGER = logging.getLogger(__name__)


class AccessTokenSession(Protocol):
    """OAuth2Session and GlocalTokenSession both expose these."""

    token: Mapping[str, Any]

    async def async_ensure_token_valid(self) -> None: ...

    async def async_get_home_graph(self) -> Any: ...


class FoyerError(Exception):
    """Foyer RPC failed."""


class FoyerAuthError(FoyerError):
    """Access token was rejected."""


class FoyerClient:
    """Call GetHomeGraph and GetTraits with a Google Home app access token."""

    def __init__(self, websession: ClientSession, tokens: AccessTokenSession) -> None:
        self._websession = websession
        self._tokens = tokens
        self._host = FOYER_HOST

    async def async_get_sensors(self) -> dict[str, tuple[RoomSensor, SensorReading]]:
        """Return Nest Temperature Sensors with current readings."""
        payload = await self._async_home_graph_payload()
        sensors = parse_home_graph(payload)
        readings = parse_traits(payload)
        if not sensors:
            summaries = foyer_device_summaries(payload)
            climate = [
                item
                for item in summaries
                if "SENSOR" in item or "THERMOSTAT" in item or "Temperature" in item
            ]
            _LOGGER.warning("Foyer types: %s", foyer_type_counts(payload))
            _LOGGER.warning(
                "Foyer sensor/thermostat devices (%s of %s): %s",
                len(climate),
                len(summaries),
                ", ".join(climate) or "none",
            )
            return {}
        missing = [
            sensor.device_id
            for sensor in sensors
            if readings.get(sensor.device_id, SensorReading()).temperature_c is None
        ]
        if missing:
            try:
                traits = await self._rpc(RPC_GET_TRAITS, traits_request(missing))
                readings = {**readings, **parse_traits(traits)}
            except FoyerError as err:
                _LOGGER.debug("GetTraits HTTP failed: %s", err)
        return {
            sensor.device_id: (sensor, readings.get(sensor.device_id, SensorReading()))
            for sensor in sensors
        }

    async def _async_home_graph_payload(self) -> dict | list:
        http_graph: dict | list | None = None
        try:
            http_graph = await self._rpc(RPC_GET_HOME_GRAPH, home_graph_request())
        except FoyerAuthError:
            raise
        except FoyerError as err:
            _LOGGER.debug("HTTP GetHomeGraph failed: %s", err)
        http_sensors = parse_home_graph(http_graph) if http_graph is not None else []
        _LOGGER.info(
            "HTTP GetHomeGraph unhide listed %s Nest Temperature Sensors",
            len(http_sensors),
        )
        if http_sensors:
            return http_graph

        grpc_graph = await self._async_grpc_home_graph()
        if grpc_graph is not None and parse_home_graph(grpc_graph):
            return grpc_graph
        if http_graph is not None:
            return http_graph
        if grpc_graph is not None:
            return grpc_graph
        return await self._rpc(RPC_GET_HOME_GRAPH, home_graph_request())

    async def _async_grpc_home_graph(self) -> dict | list | None:
        try:
            graph = await self._tokens.async_get_home_graph()
        except grpc.RpcError as err:
            if err.code() == grpc.StatusCode.UNAUTHENTICATED:
                raise FoyerAuthError(f"Foyer gRPC {err.code().name}") from err
            _LOGGER.debug("Foyer gRPC GetHomeGraph failed: %s", err)
            return None
        parts: list[dict] = []
        if hasattr(graph, "DESCRIPTOR"):
            parts.append(MessageToDict(graph, preserving_proto_field_name=True))
        elif isinstance(graph, dict):
            parts.append(graph)
        raw = getattr(self._tokens, "raw_homegraph", None)
        if raw is not None and raw is not graph and hasattr(raw, "DESCRIPTOR"):
            parts.append(MessageToDict(raw, preserving_proto_field_name=True))
        if len(parts) == 1:
            return parts[0]
        if len(parts) > 1:
            return merge_home_graphs(*parts)
        if isinstance(graph, list):
            return graph
        return None

    async def _rpc(self, path: str, body: Any) -> Any:
        await self._tokens.async_ensure_token_valid()
        token = self._tokens.token["access_token"]
        last_auth: FoyerAuthError | None = None
        hosts = list(dict.fromkeys((self._host, FOYER_HOST, FOYER_HOST_FALLBACK)))
        for host in hosts:
            try:
                data = await self._post(host, path, body, token)
            except FoyerAuthError as err:
                last_auth = err
                continue
            self._host = host
            return data
        raise last_auth or FoyerAuthError(f"Foyer {path} rejected the token")

    async def _post(self, host: str, path: str, body: Any, token: str) -> Any:
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json+protobuf; charset=UTF-8",
        }
        try:
            async with self._websession.post(
                f"{host}{path}",
                json=body,
                headers=headers,
                timeout=ClientTimeout(total=60),
            ) as response:
                if response.status in (401, 403):
                    raise FoyerAuthError(f"Foyer {path} HTTP {response.status}")
                if response.status >= 400:
                    text = await response.text()
                    raise FoyerError(f"Foyer {path} HTTP {response.status}: {text[:300]}")
                return await response.json(content_type=None)
        except (TimeoutError, ClientError) as err:
            raise FoyerError(f"Foyer {path} failed: {err}") from err

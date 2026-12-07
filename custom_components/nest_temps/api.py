"""HTTP client for Google Home Foyer json+protobuf RPCs."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol

from aiohttp import ClientError, ClientSession, ClientTimeout

from .const import FOYER_HOST, FOYER_HOST_FALLBACK, RPC_GET_HOME_GRAPH, RPC_GET_TRAITS
from .foyer import RoomSensor, SensorReading, parse_home_graph, parse_traits, traits_request


class AccessTokenSession(Protocol):
    """OAuth2Session and GlocalTokenSession both expose these."""

    token: Mapping[str, Any]

    async def async_ensure_token_valid(self) -> None: ...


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
        graph = await self._rpc(RPC_GET_HOME_GRAPH, [])
        sensors = parse_home_graph(graph)
        if not sensors:
            return {}
        traits = await self._rpc(
            RPC_GET_TRAITS, traits_request([sensor.device_id for sensor in sensors])
        )
        readings = parse_traits(traits)
        return {
            sensor.device_id: (sensor, readings.get(sensor.device_id, SensorReading()))
            for sensor in sensors
        }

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

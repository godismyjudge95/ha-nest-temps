"""HTTP client for Google Home Foyer json+protobuf RPCs."""

from __future__ import annotations

from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout
from homeassistant.helpers import config_entry_oauth2_flow

from .const import FOYER_HOST, RPC_GET_HOME_GRAPH, RPC_GET_TRAITS
from .foyer import RoomSensor, SensorReading, parse_home_graph, parse_traits, traits_request


class FoyerError(Exception):
    """Foyer RPC failed."""


class FoyerAuthError(FoyerError):
    """Access token was rejected."""


class FoyerClient:
    """Call GetHomeGraph and GetTraits with a Google OAuth session."""

    def __init__(
        self,
        websession: ClientSession,
        oauth_session: config_entry_oauth2_flow.OAuth2Session,
    ) -> None:
        self._websession = websession
        self._oauth = oauth_session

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
        await self._oauth.async_ensure_token_valid()
        token = self._oauth.token["access_token"]
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json+protobuf; charset=UTF-8",
        }
        try:
            async with self._websession.post(
                f"{FOYER_HOST}{path}",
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

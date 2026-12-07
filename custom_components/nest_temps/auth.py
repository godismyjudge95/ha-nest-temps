"""Google Home app tokens from a one-time oauth_token cookie.

Uses glocaltokens (same library as ha-google-home). Google's Android token
exchange is not something to write by hand.
"""

from __future__ import annotations

from aiohttp import ClientSession
from glocaltokens.client import GLocalAuthenticationTokens
from glocaltokens.exceptions import AuthenticationError

__all__ = ["AuthenticationError", "GlocalTokenSession", "async_exchange_oauth_token"]


class GlocalTokenSession:
    """Supplies a Home-app Bearer access token from a stored master token."""

    def __init__(
        self,
        session: ClientSession,
        *,
        master_token: str,
        android_id: str | None = None,
        username: str | None = None,
    ) -> None:
        self._client = GLocalAuthenticationTokens(
            master_token=master_token,
            android_id=android_id,
            username=username,
            session=session,
        )

    @property
    def token(self) -> dict[str, str]:
        access = self._client.access_token
        if not access:
            raise RuntimeError("call async_ensure_token_valid first")
        return {"access_token": access}

    @property
    def android_id(self) -> str:
        return self._client.android_id

    @property
    def email(self) -> str | None:
        return self._client.email

    @property
    def master_token(self) -> str:
        return self._client.master_token

    async def async_ensure_token_valid(self) -> None:
        await self._client.async_get_access_token()

    async def async_get_home_graph(self):
        """Google Home Foyer graph via gRPC (Home-app access token)."""
        return await self._client.async_get_home_graph()

    @property
    def raw_homegraph(self):
        """Unsplit GetHomeGraphResponse from the last gRPC fetch, if any."""
        return self._client.homegraph


async def async_exchange_oauth_token(
    session: ClientSession, oauth_token: str
) -> GlocalTokenSession:
    client = GLocalAuthenticationTokens(oauth_token=oauth_token, session=session)
    await client.async_get_master_token()
    await client.async_get_email()
    return GlocalTokenSession(
        session,
        master_token=client.master_token,
        android_id=client.android_id,
        username=client.email,
    )

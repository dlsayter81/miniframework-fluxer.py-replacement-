from __future__ import annotations

import asyncio
from typing import Any
import aiohttp

from . import DEFAULT_SUPER_LIBS
from .helpers import SuperLibs

DEFAULT_API_URL = "https://api.fluxer.app/v1"


class HTTPException(Exception):
    def __init__(self, status: int, text: str):
        self.status = status
        self.text = text
        super().__init__(f"Fluxer HTTP {status}: {text}")


class MiniHTTPClient:
    """Lean REST client covering the exact Fluxer endpoints used by IzzyVexis."""

    def __init__(
        self,
        token: str,
        api_url: str = DEFAULT_API_URL,
        max_retries: int = 4,
        super_libs: SuperLibs | None = None,
    ):
        self.token = token.removeprefix("Bot ").strip()
        self.api_url = api_url.rstrip("/")
        self.max_retries = max_retries
        self.super_libs = super_libs if super_libs is not None else DEFAULT_SUPER_LIBS
        self._session: aiohttp.ClientSession | None = None
        self._bucket_locks: dict[str, asyncio.Lock] = {}

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers={
                    "Authorization": f"Bot {self.token}",
                    "User-Agent": "IzzyVexis-MiniFramework/1.0",
                }
            )
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    def encode_emoji(self, emoji: Any) -> str:
        if hasattr(emoji, "id") and emoji.id:
            return f"{emoji.name}:{emoji.id}"
        raw = str(emoji.name) if (hasattr(emoji, "name") and emoji.name) else str(emoji)
        return self.super_libs.encode_reaction_emoji(raw)

    async def request(
        self,
        method: str,
        path: str,
        *,
        bucket: str | None = None,
        json_data: Any = None,
        raw_json: str | None = None,
        params: dict[str, Any] | None = None,
        reason: str | None = None,
    ) -> Any:
        url = f"{self.api_url}{path}"
        bucket_key = bucket or self.super_libs.resolve_bucket(method, path)
        lock = self._bucket_locks.setdefault(bucket_key, asyncio.Lock())

        extra_headers: dict[str, str] = {}
        if reason:
            extra_headers["X-Audit-Log-Reason"] = self.super_libs.url_encode(str(reason))
        if raw_json is not None:
            extra_headers["Content-Type"] = "application/json"

        async with lock:
            session = await self._get_session()
            for attempt in range(self.max_retries):
                req_kwargs: dict[str, Any] = {
                    "params": params,
                    "headers": extra_headers or None,
                }
                if raw_json is not None:
                    req_kwargs["data"] = raw_json.encode("utf-8")
                elif json_data is not None:
                    req_kwargs["json"] = json_data

                async with session.request(method, url, **req_kwargs) as resp:
                    if resp.status == 429:
                        body_text = await resp.text()
                        hdr = resp.headers.get("Retry-After")
                        retry_after = self.super_libs.parse_retry_after(body_text or hdr or "", 1.0)
                        await asyncio.sleep(retry_after)
                        continue

                    if 500 <= resp.status < 600 and attempt + 1 < self.max_retries:
                        await asyncio.sleep(1.0 + attempt)
                        continue

                    if resp.status == 204:
                        return None

                    text = await resp.text()
                    if resp.status >= 400:
                        raise HTTPException(resp.status, text)

                    if not text:
                        return None
                    try:
                        return await resp.json(content_type=None)
                    except Exception:
                        return text

        raise HTTPException(429, f"Exceeded max retries for {method} {path}")

    # -- Gateway --
    async def get_gateway_bot(self) -> dict[str, Any]:
        return await self.request("GET", "/gateway/bot", bucket="GET:/gateway/bot")

    # -- Messages --
    async def send_message(
        self,
        channel_id: int | str,
        *,
        content: str | None = None,
        embed: Any = None,
        embeds: list[Any] | None = None,
    ) -> dict[str, Any]:
        embed_list: list[Any] = []
        if embed is not None:
            embed_list.append(embed)
        if embeds:
            embed_list.extend(embeds)

        raw_payload = self.super_libs.build_message_payload(
            content=str(content) if content is not None else None,
            embeds=embed_list or None,
        )

        return await self.request(
            "POST",
            f"/channels/{channel_id}/messages",
            bucket=f"POST:/channels/{channel_id}/messages",
            raw_json=raw_payload,
        )

    async def edit_message(
        self,
        channel_id: int | str,
        message_id: int | str,
        *,
        content: str | None = None,
        embed: Any = None,
        embeds: list[Any] | None = None,
    ) -> dict[str, Any]:
        embed_list: list[Any] | None = None
        if embed is not None:
            embed_list = [embed]
        elif embeds is not None:
            embed_list = list(embeds)

        raw_payload = self.super_libs.build_message_payload(
            content=str(content) if content is not None else None,
            embeds=embed_list,
        )

        return await self.request(
            "PATCH",
            f"/channels/{channel_id}/messages/{message_id}",
            bucket=f"PATCH:/channels/{channel_id}/messages",
            raw_json=raw_payload,
        )

    # -- Reactions --
    async def add_reaction(
        self,
        channel_id: int | str,
        message_id: int | str,
        emoji: Any,
    ) -> None:
        encoded = self.encode_emoji(emoji)
        await self.request(
            "PUT",
            f"/channels/{channel_id}/messages/{message_id}/reactions/{encoded}/@me",
            bucket=f"REACTIONS:/channels/{channel_id}",
        )

    async def remove_reaction(
        self,
        channel_id: int | str,
        message_id: int | str,
        emoji: Any,
        user_id: int | str = "@me",
    ) -> None:
        encoded = self.encode_emoji(emoji)
        target = "@me" if str(user_id) == "@me" else str(user_id)
        await self.request(
            "DELETE",
            f"/channels/{channel_id}/messages/{message_id}/reactions/{encoded}/{target}",
            bucket=f"REACTIONS:/channels/{channel_id}",
        )

    # -- Users & DMs --
    async def get_user(self, user_id: int | str) -> dict[str, Any]:
        return await self.request("GET", f"/users/{user_id}", bucket="GET:/users")

    async def create_dm(self, recipient_id: int | str) -> dict[str, Any]:
        return await self.request(
            "POST",
            "/users/@me/channels",
            bucket="POST:/users/@me/channels",
            raw_json=self.super_libs.build_create_dm_payload(recipient_id),
        )

    # -- Channels --
    async def get_channel(self, channel_id: int | str) -> dict[str, Any]:
        return await self.request(
            "GET",
            f"/channels/{channel_id}",
            bucket=f"GET:/channels/{channel_id}",
        )

    # -- Guilds & Members --
    async def get_guild(self, guild_id: int | str) -> dict[str, Any]:
        return await self.request(
            "GET",
            f"/guilds/{guild_id}",
            bucket=f"GET:/guilds/{guild_id}",
        )

    async def get_member(self, guild_id: int | str, user_id: int | str) -> dict[str, Any]:
        return await self.request(
            "GET",
            f"/guilds/{guild_id}/members/{user_id}",
            bucket=f"GET:/guilds/{guild_id}/members",
        )

    async def add_member_role(
        self,
        guild_id: int | str,
        user_id: int | str,
        role_id: int | str,
        *,
        reason: str | None = None,
    ) -> None:
        await self.request(
            "PUT",
            f"/guilds/{guild_id}/members/{user_id}/roles/{role_id}",
            bucket=f"ROLES:/guilds/{guild_id}",
            reason=reason,
        )

    async def remove_member_role(
        self,
        guild_id: int | str,
        user_id: int | str,
        role_id: int | str,
        *,
        reason: str | None = None,
    ) -> None:
        await self.request(
            "DELETE",
            f"/guilds/{guild_id}/members/{user_id}/roles/{role_id}",
            bucket=f"ROLES:/guilds/{guild_id}",
            reason=reason,
        )
from __future__ import annotations

import asyncio
import inspect
import shlex
from typing import Any, Callable, Awaitable

from . import DEFAULT_SUPER_LIBS
from .enums import IntentConfig, Intents
from .gateway import MiniGateway
from .helpers import SuperLibs
from .helpers.alias_helper import AliasHelper
from .http import DEFAULT_API_URL, MiniHTTPClient
from .models import (
    Channel,
    Context,
    Guild,
    Member,
    Message,
    RawReactionActionEvent,
    User,
    _to_int_id,
)


class MiniBot:
    """Minimal command & event router replacing fluxer.Bot for IzzyVexis."""

    def __init__(
        self,
        command_prefix: str = "!",
        intents: Intents | IntentConfig | int | None = None,
        api_url: str = DEFAULT_API_URL,
        super_libs: SuperLibs | None = None,
    ):
        self.command_prefix = command_prefix
        self.intents = intents if isinstance(intents, IntentConfig) else IntentConfig(intents)
        self.api_url = api_url
        self.super_libs = super_libs if super_libs is not None else DEFAULT_SUPER_LIBS

        self.user: User | None = None
        self.http: MiniHTTPClient | None = None
        self.gateway: MiniGateway | None = None

        self._commands: dict[str, Callable[..., Awaitable[Any]]] = {}
        self.aliases = AliasHelper(self)
        self._events: dict[str, Callable[..., Awaitable[Any]]] = {}
        self._listeners: dict[str, list[Callable[..., Awaitable[Any]]]] = {}

        self._guilds: dict[int, Guild] = {}
        self._channels: dict[int, Channel] = {}
        self._users: dict[int, User] = {}

    # ---------------------------------------------------------
    # Decorators & Command Registration
    # ---------------------------------------------------------

    def command(
        self,
        name: str | None = None,
        aliases: list[str] | tuple[str, ...] | set[str] | None = None,
    ):
        def decorator(func: Callable[..., Awaitable[Any]]):
            cmd_name = (name or func.__name__).strip().lower()
            self._commands[cmd_name] = func
            if aliases:
                self.aliases.register_aliases(cmd_name, func, aliases)
            return func

        return decorator

    def event(self, func: Callable[..., Awaitable[Any]]):
        self._events[func.__name__] = func
        return func

    def on(self, event_name: str):
        normalized = event_name.removeprefix("on_").lower()

        def decorator(func: Callable[..., Awaitable[Any]]):
            self._listeners.setdefault(normalized, []).append(func)
            return func

        return decorator

    # ---------------------------------------------------------
    # Cache & REST Lookups
    # ---------------------------------------------------------

    def get_guild(self, guild_id: int | str | None) -> Guild | None:
        if not guild_id:
            return None
        return self._guilds.get(_to_int_id(guild_id))

    async def fetch_guild(self, guild_id: int | str) -> Guild | None:
        assert self.http is not None
        raw = await self.http.get_guild(guild_id)
        if not raw:
            return None
        guild = Guild(self, raw)
        self._guilds[guild.id] = guild
        return guild

    def get_channel(self, channel_id: int | str | None) -> Channel | None:
        if not channel_id:
            return None
        return self._channels.get(_to_int_id(channel_id))

    async def fetch_channel(self, channel_id: int | str) -> Channel | None:
        assert self.http is not None
        raw = await self.http.get_channel(channel_id)
        if not raw:
            return None
        ch = Channel(self, raw)
        self._channels[ch.id] = ch
        return ch

    def get_user(self, user_id: int | str | None) -> User | None:
        if not user_id:
            return None
        return self._users.get(_to_int_id(user_id))

    async def fetch_user(self, user_id: int | str) -> User | None:
        assert self.http is not None
        raw = await self.http.get_user(user_id)
        if not raw:
            return None
        user = User(self, raw)
        self._users[user.id] = user
        return user

    async def add_reaction(self, channel_id: int | str, message_id: int | str, emoji: Any) -> None:
        assert self.http is not None
        await self.http.add_reaction(channel_id, message_id, emoji)

    async def remove_reaction(
        self,
        channel_id: int | str,
        message_id: int | str,
        emoji: Any,
        user_id: int | str = "@me",
    ) -> None:
        assert self.http is not None
        await self.http.remove_reaction(channel_id, message_id, emoji, user_id)

    # ---------------------------------------------------------
    # Dispatch & Command Parsing
    # ---------------------------------------------------------

    async def _fire(self, event_name: str, *args: Any) -> None:
        handler = self._events.get(f"on_{event_name}")
        if handler:
            try:
                await handler(*args)
            except Exception as exc:
                self.super_libs.log_status("MINI-BOT", f"Error in on_{event_name}: {exc}")

        for listener in self._listeners.get(event_name, []):
            try:
                await listener(*args)
            except Exception as exc:
                self.super_libs.log_status("MINI-BOT", f"Error in listener {event_name}: {exc}")

    def _split_command_args(self, raw_args: str, func: Callable[..., Any]) -> list[str]:
        if not raw_args:
            return []

        sig = inspect.signature(func)
        params = [
            p
            for p in list(sig.parameters.values())[1:]  # skip ctx
            if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
        ]
        var_pos = any(p.kind == inspect.Parameter.VAR_POSITIONAL for p in sig.parameters.values())

        try:
            tokens = shlex.split(raw_args)
        except ValueError:
            tokens = raw_args.split()

        if var_pos:
            return tokens

        if not params:
            return []

        # If more tokens than parameters, join trailing tokens into the final argument
        if len(tokens) > len(params):
            head = tokens[: len(params) - 1]
            tail = " ".join(tokens[len(params) - 1 :])
            return [*head, tail]

        return tokens

    async def _handle_message(self, message: Message) -> None:
        await self._fire("message", message)

        if message.author.bot:
            return

        parsed = self.super_libs.split_command(message.content, self.command_prefix)
        if parsed is None:
            return

        cmd_name, raw_args = parsed
        cmd_name = cmd_name.strip().lower()

        cmd_func = None
        if hasattr(self.aliases, "resolve_phrase_route"):
            cmd_func = self.aliases.resolve_phrase_route(cmd_name, raw_args)

        if cmd_func is None:
            cmd_func = self._commands.get(cmd_name)

        if cmd_func is None:
            return

        ctx = Context(self, message, self.command_prefix, cmd_name)
        args = self._split_command_args(raw_args, cmd_func)
        try:
            await cmd_func(ctx, *args)
        except Exception as exc:
            self.super_libs.log_status("MINI-BOT", f"Command '!{cmd_name}' failed: {exc}")

    async def _on_gateway_dispatch(self, event_type: str, data: dict[str, Any]) -> None:
        if event_type == "READY":
            user_data = data.get("user")
            if isinstance(user_data, dict):
                self.user = User(self, user_data)
                self._users[self.user.id] = self.user
            for g in data.get("guilds") or []:
                gid = _to_int_id(g.get("id"))
                if gid > 0 and gid not in self._guilds:
                    self._guilds[gid] = Guild(self, g)
            await self._fire("ready")

        elif event_type == "GUILD_CREATE":
            guild = Guild(self, data)
            if guild.id > 0:
                self._guilds[guild.id] = guild
            for ch in data.get("channels") or []:
                ch_copy = dict(ch)
                ch_copy.setdefault("guild_id", guild.id)
                channel = Channel(self, ch_copy)
                if channel.id > 0:
                    self._channels[channel.id] = channel

        elif event_type == "CHANNEL_CREATE" or event_type == "CHANNEL_UPDATE":
            ch = Channel(self, data)
            if ch.id > 0:
                self._channels[ch.id] = ch

        elif event_type == "GUILD_MEMBER_ADD":
            guild_id = _to_int_id(data.get("guild_id"))
            member = Member(self, data, guild_id=guild_id)
            guild = self.get_guild(guild_id)
            if guild and member.id > 0:
                guild._members[member.id] = member
            await self._fire("member_join", member)

        elif event_type == "MESSAGE_CREATE":
            msg = Message(self, data)
            if msg.author.id > 0:
                self._users[msg.author.id] = msg.author
            await self._handle_message(msg)

        elif event_type == "MESSAGE_REACTION_ADD":
            payload = RawReactionActionEvent(data)
            await self._fire("raw_reaction_add", payload)

        elif event_type == "MESSAGE_REACTION_REMOVE":
            payload = RawReactionActionEvent(data)
            await self._fire("raw_reaction_remove", payload)

    # ---------------------------------------------------------
    # Lifecycle
    # ---------------------------------------------------------

    async def start(self, token: str) -> None:
        self.http = MiniHTTPClient(token, api_url=self.api_url)
        self.gateway = MiniGateway(
            self.http,
            int(self.intents),
            self._on_gateway_dispatch,
            super_libs=self.super_libs,
        )
        try:
            await self.gateway.run()
        finally:
            await self.http.close()

    def run(self, token: str | None) -> None:
        if not token:
            raise RuntimeError("Bot token is empty or missing.")
        try:
            asyncio.run(self.start(token))
        except KeyboardInterrupt:
            self.super_libs.log_status("MINI-BOT", "Shutdown requested via KeyboardInterrupt.")
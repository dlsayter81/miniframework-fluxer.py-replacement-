from __future__ import annotations
from typing import Any, TYPE_CHECKING

from . import DEFAULT_SUPER_LIBS

if TYPE_CHECKING:
    from .bot import MiniBot


def _to_int_id(val: Any) -> int:
    try:
        return int(val)
    except (TypeError, ValueError):
        return 0


def _normalize_timestamp(ts: str | int | float | None) -> str | None:
    if ts is None:
        return None
    if ts == "now":
        return DEFAULT_SUPER_LIBS.now_iso8601()
    if isinstance(ts, (int, float)):
        ms = int(ts * 1000) if abs(ts) < 10_000_000_000 else int(ts)
        return DEFAULT_SUPER_LIBS.format_iso8601_utc(ms)
    return str(ts)


class _SnowflakeMixin:
    id: int

    @property
    def created_at_ms(self) -> int:
        return DEFAULT_SUPER_LIBS.snowflake_to_unix_ms(self.id)

    @property
    def created_at_iso(self) -> str | None:
        return DEFAULT_SUPER_LIBS.snowflake_to_iso8601(self.id)


class Embed:
    def __init__(
        self,
        *,
        title: str | None = None,
        description: str | None = None,
        color: int | None = None,
        url: str | None = None,
        timestamp: str | int | float | None = None,
    ):
        self.title = title
        self.description = description
        self.color = color
        self.url = url
        self.timestamp = _normalize_timestamp(timestamp)
        self.fields: list[dict[str, Any]] = []
        self.footer: dict[str, Any] | None = None
        self.thumbnail: dict[str, Any] | None = None
        self.image: dict[str, Any] | None = None
        self.author: dict[str, Any] | None = None

    def add_field(self, *, name: str, value: str, inline: bool = False) -> Embed:
        self.fields.append({"name": str(name), "value": str(value), "inline": bool(inline)})
        return self

    def set_footer(self, *, text: str, icon_url: str | None = None) -> Embed:
        self.footer = {"text": str(text)}
        if icon_url:
            self.footer["icon_url"] = icon_url
        return self

    def set_thumbnail(self, *, url: str) -> Embed:
        self.thumbnail = {"url": str(url)}
        return self

    def set_image(self, *, url: str) -> Embed:
        self.image = {"url": str(url)}
        return self

    def set_author(self, *, name: str, url: str | None = None, icon_url: str | None = None) -> Embed:
        self.author = {"name": str(name)}
        if url:
            self.author["url"] = url
        if icon_url:
            self.author["icon_url"] = icon_url
        return self

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {}
        if self.title is not None:
            data["title"] = str(self.title)
        if self.description is not None:
            data["description"] = str(self.description)
        if self.color is not None:
            data["color"] = int(self.color)
        if self.url is not None:
            data["url"] = str(self.url)
        if self.timestamp is not None:
            data["timestamp"] = str(self.timestamp)
        if self.fields:
            data["fields"] = list(self.fields)
        if self.footer is not None:
            data["footer"] = dict(self.footer)
        if self.thumbnail is not None:
            data["thumbnail"] = dict(self.thumbnail)
        if self.image is not None:
            data["image"] = dict(self.image)
        if self.author is not None:
            data["author"] = dict(self.author)
        return data


class Emoji:
    def __init__(self, data: dict[str, Any]):
        raw_id = data.get("id")
        self.id: int | None = _to_int_id(raw_id) if raw_id else None
        self.name: str = str(data.get("name") or "")
        self.animated: bool = bool(data.get("animated", False))

    def __str__(self) -> str:
        if self.id:
            prefix = "a" if self.animated else ""
            return f"<{prefix}:{self.name}:{self.id}>"
        return self.name


class User(_SnowflakeMixin):
    def __init__(self, bot: MiniBot, data: dict[str, Any]):
        self._bot = bot
        self.id: int = _to_int_id(data.get("id"))
        self.username: str = str(data.get("username") or data.get("name") or "Unknown")
        self.global_name: str | None = data.get("global_name")
        self.discriminator: str = str(data.get("discriminator") or "0")
        self.bot: bool = bool(data.get("bot", False))

    @property
    def display_name(self) -> str:
        return self.global_name or self.username

    @property
    def mention(self) -> str:
        return f"<@{self.id}>"

    async def create_dm(self) -> Channel:
        data = await self._bot.http.create_dm(self.id)
        ch = Channel(self._bot, data)
        self._bot._channels[ch.id] = ch
        return ch

    async def send(self, content: str | None = None, *, embed: Embed | None = None, embeds: list[Embed] | None = None) -> Message:
        dm = await self.create_dm()
        return await dm.send(content, embed=embed, embeds=embeds)

    def __str__(self) -> str:
        return self.username


class Member(User):
    def __init__(self, bot: MiniBot, data: dict[str, Any], guild_id: int | str = 0):
        user_data = data.get("user") if isinstance(data.get("user"), dict) else data
        super().__init__(bot, user_data)
        self.guild_id: int = _to_int_id(data.get("guild_id") or guild_id)
        self.nick: str | None = data.get("nick")
        self.joined_at: str | None = data.get("joined_at")
        self.permissions: int = int(data.get("permissions") or 0)
        self.role_ids: set[int] = {_to_int_id(r) for r in (data.get("roles") or []) if _to_int_id(r) > 0}
        self.roles: list[RoleStub] = [RoleStub(rid) for rid in self.role_ids]

    @property
    def joined_at_ms(self) -> int | None:
        if not self.joined_at:
            return None
        return DEFAULT_SUPER_LIBS.parse_iso8601_unix_ms(self.joined_at)

    @property
    def display_name(self) -> str:
        return self.nick or self.global_name or self.username

    def has_role(self, role_id: int | str) -> bool:
        return _to_int_id(role_id) in self.role_ids

    async def add_role(self, role_id: int | str, *, reason: str | None = None) -> None:
        rid = _to_int_id(role_id)
        await self._bot.http.add_member_role(self.guild_id, self.id, rid, reason=reason)
        self.role_ids.add(rid)
        self.roles = [RoleStub(r) for r in self.role_ids]

    async def remove_role(self, role_id: int | str, *, reason: str | None = None) -> None:
        rid = _to_int_id(role_id)
        await self._bot.http.remove_member_role(self.guild_id, self.id, rid, reason=reason)
        self.role_ids.discard(rid)
        self.roles = [RoleStub(r) for r in self.role_ids]


class RoleStub:
    def __init__(self, role_id: int):
        self.id = int(role_id)


class Channel(_SnowflakeMixin):
    def __init__(self, bot: MiniBot, data: dict[str, Any]):
        self._bot = bot
        self.id: int = _to_int_id(data.get("id"))
        self.guild_id: int | None = _to_int_id(data.get("guild_id")) or None
        self.name: str = str(data.get("name") or "")
        self.type: int = int(data.get("type") or 0)

    @property
    def mention(self) -> str:
        return f"<#{self.id}>"

    async def send(
        self,
        content: str | None = None,
        *,
        embed: Embed | None = None,
        embeds: list[Embed] | None = None,
    ) -> Message:
        raw = await self._bot.http.send_message(
            self.id,
            content=content,
            embed=embed,
            embeds=embeds,
        )
        return Message(self._bot, raw)


class Guild(_SnowflakeMixin):
    def __init__(self, bot: MiniBot, data: dict[str, Any]):
        self._bot = bot
        self.id: int = _to_int_id(data.get("id"))
        self.name: str = str(data.get("name") or "Unknown Guild")
        self.owner_id: int = _to_int_id(data.get("owner_id"))
        self._members: dict[int, Member] = {}
        self._role_permissions: dict[int, int] = {
            _to_int_id(r.get("id")): int(r.get("permissions") or 0)
            for r in (data.get("roles") or [])
            if _to_int_id(r.get("id")) > 0
        }

        for m in data.get("members") or []:
            member = Member(bot, m, guild_id=self.id)
            if member.id > 0:
                self._members[member.id] = member

    def compute_member_permissions(self, member: Any) -> int:
        if member is None:
            return 0
        if int(getattr(member, "id", 0)) == self.owner_id:
            return ~0
        total = self._role_permissions.get(self.id, 0)
        for rid in getattr(member, "role_ids", ()):
            total |= self._role_permissions.get(int(rid), 0)
        return total

    def get_member(self, user_id: int | str) -> Member | None:
        return self._members.get(_to_int_id(user_id))

    async def fetch_member(self, user_id: int | str) -> Member | None:
        uid = _to_int_id(user_id)
        raw = await self._bot.http.get_member(self.id, uid)
        if not raw:
            return None
        member = Member(self._bot, raw, guild_id=self.id)
        self._members[member.id] = member
        return member


class Message(_SnowflakeMixin):
    def __init__(self, bot: MiniBot, data: dict[str, Any]):
        self._bot = bot
        self.id: int = _to_int_id(data.get("id"))
        self.channel_id: int = _to_int_id(data.get("channel_id"))
        raw_guild_id = _to_int_id(data.get("guild_id"))
        self.guild_id: int | None = raw_guild_id if raw_guild_id > 0 else None
        self.content: str = str(data.get("content") or "")
        self.timestamp: str | None = data.get("timestamp")

        author_data = data.get("author") or {}
        member_data = data.get("member")
        if member_data and self.guild_id:
            merged = dict(member_data)
            merged["user"] = author_data
            merged["guild_id"] = self.guild_id
            self.author: User | Member = Member(bot, merged, guild_id=self.guild_id)
        else:
            self.author = User(bot, author_data)

        self.channel: Channel = bot.get_channel(self.channel_id) or Channel(
            bot, {"id": self.channel_id, "guild_id": self.guild_id}
        )
        self.guild: Guild | None = bot.get_guild(self.guild_id) if self.guild_id else None

    @property
    def created_at_ms(self) -> int:
        if self.timestamp:
            parsed = DEFAULT_SUPER_LIBS.parse_iso8601_unix_ms(self.timestamp)
            if parsed is not None:
                return parsed
        return super().created_at_ms

    @property
    def created_at_iso(self) -> str | None:
        if self.timestamp:
            return self.timestamp
        return super().created_at_iso

    async def edit(
        self,
        *,
        content: str | None = None,
        embed: Embed | None = None,
        embeds: list[Any] | None = None,
    ) -> Message:
        raw = await self._bot.http.edit_message(
            self.channel_id,
            self.id,
            content=content,
            embed=embed,
            embeds=embeds,
        )
        return Message(self._bot, raw) if isinstance(raw, dict) else self

    async def add_reaction(self, emoji: Any) -> None:
        await self._bot.http.add_reaction(self.channel_id, self.id, emoji)


class RawReactionActionEvent:
    def __init__(self, data: dict[str, Any]):
        raw_gid = _to_int_id(data.get("guild_id"))
        self.guild_id: int | None = raw_gid if raw_gid > 0 else None
        self.channel_id: int = _to_int_id(data.get("channel_id"))
        self.message_id: int = _to_int_id(data.get("message_id"))
        self.user_id: int = _to_int_id(data.get("user_id"))
        self.emoji: Emoji = Emoji(data.get("emoji") or {})


class Context:
    def __init__(self, bot: MiniBot, message: Message, prefix: str, invoked_with: str):
        self.bot = bot
        self.message = message
        self.author = message.author
        self.channel = message.channel
        self.guild = message.guild
        self.guild_id: int | None = message.guild_id
        self.channel_id: int = message.channel_id
        self.prefix = prefix
        self.invoked_with = invoked_with

    async def send(
        self,
        content: str | None = None,
        *,
        embed: Embed | None = None,
        embeds: list[Embed] | None = None,
    ) -> Message:
        return await self.channel.send(content, embed=embed, embeds=embeds)
from __future__ import annotations
import enum


class GatewayOpcode(enum.IntEnum):
    DISPATCH = 0
    HEARTBEAT = 1
    IDENTIFY = 2
    PRESENCE_UPDATE = 3
    VOICE_STATE_UPDATE = 4
    RESUME = 6
    RECONNECT = 7
    REQUEST_GUILD_MEMBERS = 8
    INVALID_SESSION = 9
    HELLO = 10
    HEARTBEAT_ACK = 11


class GatewayCloseCode(enum.IntEnum):
    UNKNOWN_ERROR = 4000
    UNKNOWN_OPCODE = 4001
    DECODE_ERROR = 4002
    NOT_AUTHENTICATED = 4003
    AUTHENTICATION_FAILED = 4004
    ALREADY_AUTHENTICATED = 4005
    INVALID_SEQ = 4007
    RATE_LIMITED = 4008
    SESSION_TIMED_OUT = 4009
    INVALID_SHARD = 4010
    SHARDING_REQUIRED = 4011
    INVALID_API_VERSION = 4012
    INVALID_INTENTS = 4013
    DISALLOWED_INTENTS = 4014

    @property
    def is_reconnectable(self) -> bool:
        return self not in {
            self.AUTHENTICATION_FAILED,
            self.INVALID_SHARD,
            self.SHARDING_REQUIRED,
            self.INVALID_API_VERSION,
            self.INVALID_INTENTS,
            self.DISALLOWED_INTENTS,
        }


class Permissions(enum.IntFlag):
    CREATE_INVITE = 1 << 0
    KICK_MEMBERS = 1 << 1
    BAN_MEMBERS = 1 << 2
    ADMINISTRATOR = 1 << 3
    MANAGE_CHANNELS = 1 << 4
    MANAGE_GUILD = 1 << 5
    ADD_REACTIONS = 1 << 6
    VIEW_AUDIT_LOG = 1 << 7
    PRIORITY_SPEAKER = 1 << 8
    STREAM = 1 << 9
    VIEW_CHANNEL = 1 << 10
    SEND_MESSAGES = 1 << 11
    SEND_TTS_MESSAGES = 1 << 12
    MANAGE_MESSAGES = 1 << 13
    EMBED_LINKS = 1 << 14
    ATTACH_FILES = 1 << 15
    READ_MESSAGE_HISTORY = 1 << 16
    MENTION_EVERYONE = 1 << 17
    USE_EXTERNAL_EMOJIS = 1 << 18
    CONNECT = 1 << 20
    SPEAK = 1 << 21
    MUTE_MEMBERS = 1 << 22
    DEAFEN_MEMBERS = 1 << 23
    MOVE_MEMBERS = 1 << 24
    USE_VOICE_ACTIVITY_DETECTION = 1 << 25
    CHANGE_NICKNAME = 1 << 26
    MANAGE_NICKNAMES = 1 << 27
    MANAGE_ROLES = 1 << 28
    MANAGE_WEBHOOKS = 1 << 29
    MANAGE_EXPRESSIONS = 1 << 30
    USE_EXTERNAL_STICKERS = 1 << 33
    MODERATE_MEMBERS = 1 << 40
    CREATE_EXPRESSIONS = 1 << 43
    PIN_MESSAGES = 1 << 51
    BYPASS_SLOWMODE = 1 << 52
    UPDATE_RTC_REGION = 1 << 53


class Intents(enum.IntFlag):
    GUILDS = 1 << 0
    GUILD_MEMBERS = 1 << 1
    GUILD_MODERATION = 1 << 2
    GUILD_EMOJIS_AND_STICKERS = 1 << 3
    GUILD_INTEGRATIONS = 1 << 4
    GUILD_WEBHOOKS = 1 << 5
    GUILD_INVITES = 1 << 6
    GUILD_VOICE_STATES = 1 << 7
    GUILD_PRESENCES = 1 << 8
    GUILD_MESSAGES = 1 << 9
    GUILD_MESSAGE_REACTIONS = 1 << 10
    GUILD_MESSAGE_TYPING = 1 << 11
    DIRECT_MESSAGES = 1 << 12
    DIRECT_MESSAGE_REACTIONS = 1 << 13
    DIRECT_MESSAGE_TYPING = 1 << 14
    MESSAGE_CONTENT = 1 << 15

    @classmethod
    def default(cls) -> Intents:
        value = cls(0)
        for intent in cls:
            if intent not in (cls.GUILD_MEMBERS, cls.GUILD_PRESENCES, cls.MESSAGE_CONTENT):
                value |= intent
        return value

    @classmethod
    def all(cls) -> Intents:
        value = cls(0)
        for intent in cls:
            value |= intent
        return value

    @classmethod
    def none(cls) -> Intents:
        return cls(0)


class IntentConfig:
    """Mutable wrapper supporting `intents.members = True`, `intents.message_content = True`, etc."""

    def __init__(self, flags: Intents | int | None = None):
        self._flags = Intents(flags) if flags is not None else Intents.default()

    def _set_flag(self, flag: Intents, enabled: bool) -> None:
        if enabled:
            self._flags |= flag
        else:
            self._flags &= ~flag

    @property
    def members(self) -> bool:
        return bool(self._flags & Intents.GUILD_MEMBERS)

    @members.setter
    def members(self, value: bool) -> None:
        self._set_flag(Intents.GUILD_MEMBERS, bool(value))

    @property
    def message_content(self) -> bool:
        return bool(self._flags & Intents.MESSAGE_CONTENT)

    @message_content.setter
    def message_content(self, value: bool) -> None:
        self._set_flag(Intents.MESSAGE_CONTENT, bool(value))

    @property
    def reactions(self) -> bool:
        return bool(self._flags & (Intents.GUILD_MESSAGE_REACTIONS | Intents.DIRECT_MESSAGE_REACTIONS))

    @reactions.setter
    def reactions(self, value: bool) -> None:
        self._set_flag(Intents.GUILD_MESSAGE_REACTIONS | Intents.DIRECT_MESSAGE_REACTIONS, bool(value))

    @property
    def presences(self) -> bool:
        return bool(self._flags & Intents.GUILD_PRESENCES)

    @presences.setter
    def presences(self, value: bool) -> None:
        self._set_flag(Intents.GUILD_PRESENCES, bool(value))

    def __int__(self) -> int:
        return int(self._flags)

    def __or__(self, other: Intents | IntentConfig | int) -> IntentConfig:
        return IntentConfig(int(self) | int(other))
from __future__ import annotations

import sys

from .helpers import SuperLibs, load_super_libs, report_super_bins

# Load and report super_bins immediately at framework import time
DEFAULT_SUPER_LIBS: SuperLibs = load_super_libs()
report_super_bins(DEFAULT_SUPER_LIBS)

from . import checks, enums
from .bot import MiniBot as Bot
from .enums import GatewayCloseCode, GatewayOpcode, IntentConfig, Intents as IntentsFlag, Permissions
from .http import HTTPException, MiniHTTPClient
from .models import Channel, Context, Embed, Emoji, Guild, Member, Message, RawReactionActionEvent, User


class _IntentsNamespace:
    """Provides `Intents.default()`, `Intents.all()`, `Intents.none()` returning mutable IntentConfig."""

    GUILDS = IntentsFlag.GUILDS
    GUILD_MEMBERS = IntentsFlag.GUILD_MEMBERS
    GUILD_MESSAGES = IntentsFlag.GUILD_MESSAGES
    GUILD_MESSAGE_REACTIONS = IntentsFlag.GUILD_MESSAGE_REACTIONS
    DIRECT_MESSAGES = IntentsFlag.DIRECT_MESSAGES
    MESSAGE_CONTENT = IntentsFlag.MESSAGE_CONTENT

    @staticmethod
    def default() -> IntentConfig:
        return IntentConfig(IntentsFlag.default())

    @staticmethod
    def all() -> IntentConfig:
        return IntentConfig(IntentsFlag.all())

    @staticmethod
    def none() -> IntentConfig:
        return IntentConfig(IntentsFlag.none())


Intents = _IntentsNamespace
IntentsCompat = _IntentsNamespace

# Alias sys.modules['fluxer'] so submodule imports (`from fluxer.checks import ...`,
# `from fluxer.enums import ...`) resolve to `mini_framework` without loading the external package.
sys.modules["fluxer"] = sys.modules[__name__]
sys.modules["fluxer.checks"] = checks
sys.modules["fluxer.enums"] = enums

__all__ = [
    "Bot",
    "Channel",
    "Context",
    "DEFAULT_SUPER_LIBS",
    "Embed",
    "Emoji",
    "GatewayCloseCode",
    "GatewayOpcode",
    "Guild",
    "HTTPException",
    "IntentConfig",
    "Intents",
    "IntentsCompat",
    "IntentsFlag",
    "Member",
    "Message",
    "MiniHTTPClient",
    "Permissions",
    "RawReactionActionEvent",
    "SuperLibs",
    "User",
    "checks",
    "enums",
    "load_super_libs",
    "report_super_bins",
]
from __future__ import annotations

import functools
from typing import Any, Callable, Awaitable

from .enums import Permissions


def has_permission(required: Permissions | int):
    """Decorator checking guild member permissions (or guild owner) before running a command."""
    req_bits = int(required)

    def decorator(func: Callable[..., Awaitable[Any]]):
        @functools.wraps(func)
        async def wrapper(ctx: Any, *args: Any, **kwargs: Any):
            guild = getattr(ctx, "guild", None)
            author = getattr(ctx, "author", None)

            if guild is not None and author is not None:
                if int(getattr(guild, "owner_id", 0)) == int(getattr(author, "id", -1)):
                    return await func(ctx, *args, **kwargs)

            perms = int(getattr(author, "permissions", 0))
            if (perms & int(Permissions.ADMINISTRATOR)) or (perms & req_bits) == req_bits:
                return await func(ctx, *args, **kwargs)

            if guild is not None and hasattr(guild, "compute_member_permissions"):
                computed = guild.compute_member_permissions(author)
                if (computed & int(Permissions.ADMINISTRATOR)) or (computed & req_bits) == req_bits:
                    return await func(ctx, *args, **kwargs)

            if hasattr(ctx, "send"):
                await ctx.send("❌ You do not have permission to use this command.")
            return None

        return wrapper

    return decorator
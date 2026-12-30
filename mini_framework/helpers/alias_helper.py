from collections.abc import Iterable
from typing import Any, Awaitable, Callable

CommandFunc = Callable[..., Awaitable[Any]]
PhraseMatcher = Callable[[str], bool]
AliasInput = Iterable[str] | None


class AliasHelper:
    """Tracks multi-char command aliases and generic phrase routes."""

    def __init__(self, bot: Any) -> None:
        self.bot = bot
        self._aliases_by_primary: dict[str, list[str]] = {}
        self._primary_by_alias: dict[str, str] = {}
        # Generic phrase routes: {trigger_cmd: [(matcher_fn, target_func), ...]}
        self._phrase_routes: dict[str, list[tuple[PhraseMatcher, CommandFunc]]] = {}

    @staticmethod
    def normalize_aliases(aliases: AliasInput) -> list[str]:
        if aliases is None:
            return []
        if isinstance(aliases, (str, bytes)) or not isinstance(aliases, Iterable):
            raise TypeError("Aliases must be an iterable of strings.")

        cleaned: list[str] = []
        for alias in aliases:
            if not isinstance(alias, str):
                raise TypeError("Each alias must be a string.")
            norm = alias.strip().lower()
            if len(norm) > 1 and norm not in cleaned:
                cleaned.append(norm)
        return cleaned

    def register_aliases(
        self,
        primary_name: str,
        func: CommandFunc,
        aliases: AliasInput = None,
    ) -> list[str]:
        primary = primary_name.strip().lower()
        commands_map = getattr(self.bot, "_commands", None)
        if not isinstance(commands_map, dict):
            return []

        bucket = self._aliases_by_primary.setdefault(primary, [])
        registered_now: list[str] = []

        for alias in self.normalize_aliases(aliases):
            if alias == primary:
                continue
            if alias in commands_map:
                existing_primary = self._primary_by_alias.get(alias)
                if existing_primary != primary:
                    continue

            commands_map[alias] = func
            self._primary_by_alias[alias] = primary
            if alias not in bucket:
                bucket.append(alias)
            registered_now.append(alias)

        return registered_now

    def register_phrase_route(
        self,
        trigger_cmd: str,
        matcher: PhraseMatcher,
        target_func: CommandFunc,
    ) -> None:
        """Route `!<trigger_cmd> <raw_args>` to `target_func` whenever `matcher(raw_args)` is True."""
        key = trigger_cmd.strip().lower()
        if len(key) <= 1:
            raise ValueError("trigger_cmd must be at least 2 characters.")
        self._phrase_routes.setdefault(key, []).append((matcher, target_func))

    def resolve_phrase_route(self, cmd_name: str, raw_args: str) -> CommandFunc | None:
        routes = self._phrase_routes.get(cmd_name.strip().lower())
        if not routes:
            return None
        for matcher, target_func in routes:
            if matcher(raw_args):
                return target_func
        return None
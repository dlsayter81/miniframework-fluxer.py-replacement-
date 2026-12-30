from __future__ import annotations

from typing import Any

from .super_path_scopes import super_bin_path, super_bin_relpath


def report_super_bins(bot_or_libs: Any = None) -> list[str]:
    """Logs all active super_bins native binaries during bot startup."""
    super_libs = getattr(bot_or_libs, "super_libs", bot_or_libs)
    loaded: list[str] = []

    if super_libs is None:
        print("[SUPER_BINS] SuperLibs not initialized (running pure-Python fallback).")
        return loaded

    registry = [
        ("console_lib", "startup_log_helper"),
        ("gateway_lib", "mf_gateway_helper"),
        ("json_lib", "mf_json_helper"),
        ("http_lib", "mf_http_helper"),
        ("time_lib", "mf_time_utils"),
    ]

    for attr_name, lib_name in registry:
        handle = getattr(super_libs, attr_name, None)
        rel_path = super_bin_relpath(lib_name)
        if handle is not None:
            super_libs.log_super_bin(rel_path)
            loaded.append(rel_path)
        else:
            on_disk = super_bin_path(lib_name).exists()
            status = "not bound" if on_disk else "not compiled (Python fallback active)"
            super_libs.log_status("SUPER_BINS", f"Skipped {rel_path} — {status}")

    return loaded
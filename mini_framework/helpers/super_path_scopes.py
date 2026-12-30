from __future__ import annotations

import sys
from pathlib import Path

# Root directory of the mini_framework package
FRAMEWORK_ROOT: Path = Path(__file__).resolve().parents[1]

# Subdirectories inside mini_framework
HELPERS_DIR: Path = FRAMEWORK_ROOT / "helpers"
SUPER_BINS_ROOT: Path = FRAMEWORK_ROOT / "super_bins"
SUPER_SOURCE_DIR: Path = SUPER_BINS_ROOT / "source"

# Platform-specific native binary resolution
PLATFORM_NAME: str = "windows" if sys.platform == "win32" else "linux"
LIB_EXT: str = ".dll" if sys.platform == "win32" else ".so"
SUPER_BIN_DIR: Path = SUPER_BINS_ROOT / PLATFORM_NAME


def super_bin_path(lib_name: str) -> Path:
    """Return the full Path to a platform-specific native binary in super_bins/."""
    stem = lib_name.removesuffix(".dll").removesuffix(".so")
    return SUPER_BIN_DIR / f"{stem}{LIB_EXT}"


def super_bin_relpath(lib_name: str) -> str:
    """Return a clean display path (e.g. 'mini_framework/super_bins/windows/mf_gateway_helper.dll')."""
    stem = lib_name.removesuffix(".dll").removesuffix(".so")
    return f"mini_framework/super_bins/{PLATFORM_NAME}/{stem}{LIB_EXT}"


def super_source_path(filename: str) -> Path:
    """Return the full Path to a C++ source file in super_bins/source/."""
    return SUPER_SOURCE_DIR / filename
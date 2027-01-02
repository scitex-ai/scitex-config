#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Timestamp: "2026-11-28 (ywatanabe)"
# File: ./src/scitex_config/_PriorityConfig.py


"""
Priority-based configuration resolver.

Functionalities
---------------
- `PriorityConfig.resolve()` — precedence cascade `direct → config_dict → env → default`.
- `read_dotenv()` — parse `.env` file(s) into a returned mapping; never touches `os.environ`.
- `load_dotenv()` — explicit opt-in: copy the named keys of a `.env` mapping into `os.environ`.
- `get_scitex_dir()` — resolve `$SCITEX_DIR` (direct → env → `~/.scitex`); reads no `.env`.

IO
--
- Reads: process env, `.env` files (cwd, `$HOME`, walk-up parents), config dicts.
  Nothing is read at import time.
- Writes: `os.environ` only inside an explicit `load_dotenv()` call (only keys
  not already set — process env wins).

Dependencies
------------
- stdlib (`os`, `pathlib`, `typing`, `warnings`) + `scitex-logging`.

Based on priority-config by ywatanabe (https://github.com/ywatanabe1989/priority-config),
incorporated into scitex for self-contained configuration management. Config-dict
values (from YAML or passed dict) take priority over environment variables, following
the Scholar module's CascadeConfig pattern.
"""

import os
import warnings
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Type, Union

from ._env_loader import parse_src_file


def _find_dotenv_files(
    walk_up: bool = False,
    stop_at: Optional[Union[str, Path]] = None,
) -> List[Path]:
    """Return the ``.env`` files a search would use, closest first.

    ``walk_up=False``: the first existing of ``cwd/.env`` and ``$HOME/.env``.
    ``walk_up=True``: every ``.env`` from ``cwd`` up to ``stop_at`` (default
    ``$HOME``; inclusive) or the filesystem root.
    """
    if not walk_up:
        for path in (Path.cwd() / ".env", Path.home() / ".env"):
            if path.is_file():
                return [path]
        return []

    cwd = Path.cwd().resolve()
    home = Path.home().resolve()
    stop_dir = Path(stop_at).expanduser().resolve() if stop_at is not None else home

    collected: List[Path] = []
    current = cwd
    visited: set = set()
    while True:
        resolved = current.resolve()
        if resolved in visited:
            break
        visited.add(resolved)

        candidate = current / ".env"
        if candidate.is_file():
            collected.append(candidate)

        if resolved == stop_dir:
            break

        parent = current.parent
        if parent == current:
            break
        current = parent
    return collected


def _explicit_dotenv_file(dotenv_path: Union[str, Path]) -> Path:
    """Validate an explicitly named ``.env`` path; fail loudly when unusable."""
    path = Path(dotenv_path).expanduser()
    if not path.exists():
        raise FileNotFoundError(f"dotenv file not found: {path}")
    if not path.is_file():
        raise IsADirectoryError(f"dotenv path is not a regular file: {path}")
    return path


def read_dotenv(
    dotenv_path: Optional[Union[str, Path]] = None,
    *,
    walk_up: bool = False,
    stop_at: Optional[Union[str, Path]] = None,
) -> Dict[str, str]:
    """Parse ``.env`` file(s) and return their variables as a new dict.

    Pure read: ``os.environ`` is never modified. Use this to look values up
    without exporting them to the process or its subprocesses.

    Search order is the same as :func:`load_dotenv`:

    - ``dotenv_path`` given: that file only. A missing path or a directory
      raises (``FileNotFoundError`` / ``IsADirectoryError``).
    - ``walk_up=False`` (default): the first existing of ``cwd/.env`` and
      ``$HOME/.env``.
    - ``walk_up=True``: every ``.env`` from ``cwd`` up to ``stop_at``
      (default ``$HOME``, inclusive); for a key defined in several files the
      file closest to ``cwd`` wins.

    Returns
    -------
    dict
        ``{name: value}``; empty when the search found no file.
    """
    if dotenv_path is not None:
        return dict(parse_src_file(_explicit_dotenv_file(dotenv_path)))

    merged: Dict[str, str] = {}
    # Closest file first; keep the first value seen so the closest .env wins.
    for path in _find_dotenv_files(walk_up=walk_up, stop_at=stop_at):
        for key, value in parse_src_file(path).items():
            merged.setdefault(key, value)
    return merged


def load_dotenv(
    dotenv_path: Optional[Union[str, Path]] = None,
    *,
    walk_up: bool = False,
    stop_at: Optional[Union[str, Path]] = None,
    keys: Optional[Iterable[str]] = None,
) -> bool:
    """Explicitly export ``.env`` variables into ``os.environ``.

    This is the only function in the package that writes ``.env`` content
    into the process environment, and nothing in the package calls it
    implicitly (since 0.4.0 importing the package or constructing its objects
    never does). Values written here are inherited by every subprocess, so
    name the variables you need with ``keys``.

    Precedence: an existing process env var is never overridden
    (process env > closest .env > ... > farthest .env).

    Parameters
    ----------
    dotenv_path : str or Path, optional
        Explicit file. A missing path or a directory raises.
    walk_up : bool, optional
        Walk parent dirs from cwd (see :func:`read_dotenv`). Ignored when
        ``dotenv_path`` is given.
    stop_at : str or Path, optional
        Inclusive stop directory for the walk (default ``$HOME``).
    keys : iterable of str, optional
        Variables to export. Keys absent from the file(s) are skipped.
        ``None`` exports every variable and emits a ``DeprecationWarning``;
        pass the names explicitly.

    Returns
    -------
    bool
        True if at least one ``.env`` file was found and parsed, False when
        a search (no ``dotenv_path``) found none.
    """
    if dotenv_path is None and not _find_dotenv_files(walk_up=walk_up, stop_at=stop_at):
        return False
    mapping = read_dotenv(dotenv_path, walk_up=walk_up, stop_at=stop_at)

    if keys is None:
        warnings.warn(
            "load_dotenv() without keys= exports every .env variable (including "
            "credentials) to os.environ and all subprocesses; pass keys=[...] "
            "naming the variables you need, or use read_dotenv() for a mapping.",
            DeprecationWarning,
            stacklevel=2,
        )
        selected = mapping
    else:
        if isinstance(keys, str):
            raise TypeError("keys must be an iterable of names, not a single string")
        wanted = list(keys)
        selected = {k: mapping[k] for k in wanted if k in mapping}

    for key, value in selected.items():
        if key not in os.environ:
            os.environ[key] = value
    return True


def get_scitex_dir(direct_val: Optional[str] = None) -> Path:
    """Get SCITEX_DIR with priority: direct → env → default.

    No ``.env`` file is read (since 0.4.2): SciTeX packages take settings from
    the process environment or from ``{~,<project-root>}/.scitex/``, never from
    ``.env``. Export ``SCITEX_DIR`` in the shell to move the state root.

    Parameters
    ----------
    direct_val : str, optional
        Direct value (highest precedence)

    Returns
    -------
    Path
        Resolved SCITEX_DIR path
    """
    if direct_val is not None:
        return Path(direct_val).expanduser()

    env_val = os.getenv("SCITEX_DIR")
    if env_val:
        return Path(env_val).expanduser()

    return Path.home() / ".scitex"


class PriorityConfig:
    """Universal config resolver with precedence: direct → config_dict → env → default

    Config dict (from YAML or passed dict) takes priority over env variables.
    This follows the Scholar module's CascadeConfig pattern.

    Examples
    --------
    >>> from scitex_config import PriorityConfig
    >>> config = PriorityConfig(config_dict={"port": 3000}, env_prefix="SCITEX_")
    >>> port = config.resolve("port", None, default=8000, type=int)
    3000  # from config_dict (highest after direct)
    >>> # With env: SCITEX_PORT=5000 python script.py
    >>> port = config.resolve("port", None, default=8000, type=int)
    3000  # config_dict takes precedence over env
    >>> port = config.resolve("port", 9000, default=8000, type=int)
    9000  # direct value takes highest precedence
    """

    SENSITIVE_EXPRESSIONS = [
        "API",
        "PASSWORD",
        "SECRET",
        "TOKEN",
        "KEY",
        "PASS",
        "AUTH",
        "CREDENTIAL",
        "PRIVATE",
        "CERT",
    ]

    def __init__(
        self,
        config_dict: Optional[Dict[str, Any]] = None,
        env_prefix: str = "",
        auto_uppercase: bool = True,
    ):
        """Initialize PriorityConfig.

        Parameters
        ----------
        config_dict : dict, optional
            Dictionary with configuration values
        env_prefix : str
            Prefix for environment variables (e.g., ``SCITEX_``).
        auto_uppercase : bool
            Whether to uppercase keys for env lookup
        """
        self.config_dict = config_dict or {}
        self.env_prefix = env_prefix
        self.auto_uppercase = auto_uppercase
        self.resolution_log: List[Dict[str, Any]] = []

    def __repr__(self) -> str:
        return f"PriorityConfig(prefix='{self.env_prefix}', configs={len(self.config_dict)})"

    def get(self, key: str) -> Any:
        """Get value from config dict only."""
        return self.config_dict.get(key)

    def resolve(
        self,
        key: str,
        direct_val: Any = None,
        default: Any = None,
        type: Type = str,
        mask: Optional[bool] = None,
    ) -> Any:
        """Get value with precedence hierarchy.

        Precedence: direct → config_dict → env → default

        This follows the Scholar module's CascadeConfig pattern where
        config dict takes higher priority than environment variables.

        Parameters
        ----------
        key : str
            Configuration key to resolve
        direct_val : Any, optional
            Direct value (highest precedence)
        default : Any, optional
            Default value if not found elsewhere
        type : Type
            Type conversion (str, int, float, bool, list)
        mask : bool, optional
            Retained for compatibility. Reports always mask sensitive values.

        Returns
        -------
        Any
            Resolved configuration value
        """
        source = None
        final_value = None

        # Replace dots with underscores for env key (e.g., axes.width_mm -> AXES_WIDTH_MM)
        normalized_key = key.replace(".", "_")
        env_key = f"{self.env_prefix}{normalized_key.upper() if self.auto_uppercase else normalized_key}"
        env_val = os.getenv(env_key)

        # Priority: direct → config_dict → env → default
        if direct_val is not None:
            source = "direct"
            final_value = direct_val
        elif key in self.config_dict:
            source = "config_dict"
            final_value = self.config_dict[key]
        elif env_val:
            source = f"env:{env_key}"
            final_value = self._convert_type(env_val, type)
        else:
            source = "default"
            final_value = default

        self._record_resolution(key, source, final_value, type)
        return final_value

    def _record_resolution(
        self,
        key: str,
        source: str,
        final_value: Any,
        type: Type,
    ) -> None:
        if self._is_sensitive(key):
            display_value = self._mask_value(final_value)
        else:
            try:
                display_value = self._redact_nested(final_value, set())
            except RecursionError:
                display_value = "****"

        self.resolution_log.append(
            {
                "key": key,
                "source": source,
                "value": display_value,
                "type": type.__name__,
            }
        )

    def print_resolutions(self) -> None:
        """Print how each config was resolved."""
        from scitex_logging import getPlainConsole

        plain = getPlainConsole(__name__)
        if not self.resolution_log:
            plain.emit("No configurations resolved yet")
            return

        plain.emit("Configuration Resolution Log:")
        plain.emit("-" * 50)
        for entry in self.resolution_log:
            plain.emit(
                f"{entry['key']:<20} = {entry['value']!s:<20} ({entry['source']})"
            )

    def clear_log(self) -> None:
        """Clear resolution log."""
        self.resolution_log = []

    def _convert_type(self, value: str, type: Type) -> Any:
        """Convert string value to specified type."""
        if type == int:
            return int(value)
        elif type == float:
            return float(value)
        elif type == bool:
            return value.lower() in ("true", "1", "yes")
        elif type == list:
            return value.split(",")
        return value

    def _is_sensitive(self, key: str) -> bool:
        """Check if key contains sensitive expressions."""
        key_upper = key.upper()
        return any(expr in key_upper for expr in self.SENSITIVE_EXPRESSIONS)

    def _redact_nested(self, value: Any, ancestors: set[int]) -> Any:
        """Build a report copy of containers, masking values by key."""
        if not isinstance(value, (Mapping, Sequence)) or isinstance(
            value, (str, bytes, bytearray, memoryview, range)
        ):
            return value

        identity = id(value)
        if identity in ancestors:
            return "<recursive>"
        ancestors.add(identity)
        try:
            if isinstance(value, Mapping):
                return {
                    key: "****"
                    if isinstance(key, str) and self._is_sensitive(key)
                    else self._redact_nested(item, ancestors)
                    for key, item in value.items()
                }
            items = [self._redact_nested(item, ancestors) for item in value]
            return tuple(items) if isinstance(value, tuple) else items
        finally:
            ancestors.remove(identity)

    def _mask_value(self, value: Any) -> Optional[str]:
        """Mask sensitive values for display."""
        if value is None:
            return None
        if not isinstance(value, (str, bytes, int, float)):
            return "****"
        value_str = str(value)
        if len(value_str) <= 4:
            return "****"
        return value_str[:2] + "*" * (len(value_str) - 4) + value_str[-2:]


# EOF

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# File: ./tests/integration/test_dotenv_no_side_effects.py

"""Importing scitex_config must not read a ``.env`` or mutate ``os.environ``.

Regression tests for scitex-config#47: importing the package used to copy
``$HOME/.env`` (every key, credentials included) into ``os.environ``, so each
subprocess inherited them. The import scenarios run a fresh interpreter with a
real temporary ``$HOME`` holding a real ``.env`` file; nothing is mocked.
"""

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Dict, Iterator

import pytest

from scitex_config import (
    ScitexConfig,
    ScitexPaths,
    get_scitex_dir,
    load_dotenv,
    read_dotenv,
)

FAKE_KEYS = ("FAKE_SERVICE_API_KEY", "FAKE_DB_PASSWORD", "SCITEX_FAKE_TOKEN")
FAKE_VALUE = "fake-value-not-a-secret"


def _make_home(root: Path) -> Dict[str, Path]:
    """Create ``root/home/.env`` (secret-shaped keys + SCITEX_DIR) and an empty project."""
    home = root / "home"
    project = root / "project"
    scitex_dir = root / "scitex-from-dotenv"
    home.mkdir()
    project.mkdir()
    lines = [f"{key}={FAKE_VALUE}" for key in FAKE_KEYS]
    lines.append(f"SCITEX_DIR={scitex_dir}")
    (home / ".env").write_text("\n".join(lines) + "\n")
    return {"home": home, "project": project, "scitex_dir": scitex_dir}


@pytest.fixture
def env_var_guard() -> Iterator[None]:
    """Snapshot os.environ and restore on teardown."""
    original = dict(os.environ)
    try:
        yield
    finally:
        for key in list(os.environ):
            if key not in original:
                del os.environ[key]
        for key, value in original.items():
            os.environ[key] = value


@pytest.fixture
def cwd_guard() -> Iterator[None]:
    """Snapshot cwd and restore on teardown."""
    original = Path.cwd()
    try:
        yield
    finally:
        os.chdir(original)


@pytest.fixture
def home_with_dotenv(tmp_path: Path) -> Dict[str, Path]:
    """A temporary HOME whose ``.env`` holds secret-shaped keys and SCITEX_DIR."""
    return _make_home(tmp_path)


@pytest.fixture
def inside_fake_home(
    home_with_dotenv: Dict[str, Path], env_var_guard: None, cwd_guard: None
) -> Dict[str, Path]:
    """In-process: HOME points at the fake home, cwd at the empty project."""
    for key in FAKE_KEYS + ("SCITEX_DIR",):
        os.environ.pop(key, None)
    os.environ["HOME"] = str(home_with_dotenv["home"])
    os.chdir(home_with_dotenv["project"])
    return home_with_dotenv


_IMPORT_PROBE = """
import json, os, subprocess, sys

dotenv_opens = []

def _audit(event, args):
    if event == "open" and args and isinstance(args[0], (str, bytes, os.PathLike)):
        name = os.fsdecode(args[0])
        if os.path.basename(name) == ".env":
            dotenv_opens.append(name)

sys.addaudithook(_audit)
before = dict(os.environ)

import scitex_config
from scitex_config import ScitexConfig, ScitexPaths, get_config, get_paths

ScitexPaths()
get_paths()
ScitexConfig()
get_config()
opens_during_import = list(dotenv_opens)
after_import = dict(os.environ)

base = str(get_paths().base)
after_base = dict(os.environ)
opens_on_base = dotenv_opens[len(opens_during_import):]

child = subprocess.run(
    [sys.executable, "-c", "import json, os; print(json.dumps(sorted(os.environ)))"],
    capture_output=True, text=True, check=True,
)
print(json.dumps({
    "opens_during_import": opens_during_import,
    "added_on_import": sorted(set(after_import) - set(before)),
    "changed_on_import": sorted(k for k in before if after_import.get(k) != before[k]),
    "added_on_base": sorted(set(after_base) - set(before)),
    "opens_on_base": opens_on_base,
    "base": base,
    "child_keys": json.loads(child.stdout),
}))
"""


@pytest.fixture(scope="module")
def import_report(tmp_path_factory: pytest.TempPathFactory) -> dict:
    """Run the import probe once in a fresh interpreter with a fake HOME."""
    paths = _make_home(tmp_path_factory.mktemp("import-probe"))
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in FAKE_KEYS and key != "SCITEX_DIR"
    }
    env["HOME"] = str(paths["home"])
    env["PYTHONPATH"] = os.pathsep.join(p for p in sys.path if p)
    result = subprocess.run(
        [sys.executable, "-c", textwrap.dedent(_IMPORT_PROBE)],
        cwd=str(paths["project"]),
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError(f"import probe failed:\n{result.stderr}")
    report = json.loads(result.stdout.strip().splitlines()[-1])
    report["expected_base"] = str(paths["home"] / ".scitex")
    return report


class TestImportHasNoEnvSideEffects:
    """A fresh interpreter importing the package with a populated $HOME/.env."""

    def test_import_and_construction_open_no_dotenv_file(
        self, import_report: dict
    ) -> None:
        # Arrange
        opens = import_report["opens_during_import"]
        # Act
        count = len(opens)
        # Assert
        assert count == 0, opens

    def test_import_adds_no_environ_key(self, import_report: dict) -> None:
        # Arrange
        added = import_report["added_on_import"]
        # Act
        count = len(added)
        # Assert
        assert count == 0, added

    def test_import_changes_no_environ_value(self, import_report: dict) -> None:
        # Arrange
        changed = import_report["changed_on_import"]
        # Act
        count = len(changed)
        # Assert
        assert count == 0, changed

    def test_scitex_dir_ignores_dotenv(self, import_report: dict) -> None:
        """SCITEX_DIR in $HOME/.env is ignored; the default ~/.scitex is used."""
        # Arrange
        expected = import_report["expected_base"]
        # Act
        base = import_report["base"]
        # Assert
        assert base == expected

    def test_resolving_base_opens_no_dotenv_file(self, import_report: dict) -> None:
        # Arrange
        opens = import_report["opens_on_base"]
        # Act
        count = len(opens)
        # Assert
        assert count == 0, opens

    def test_resolving_base_exports_nothing(self, import_report: dict) -> None:
        # Arrange
        added = import_report["added_on_base"]
        # Act
        count = len(added)
        # Assert
        assert count == 0, added

    def test_subprocess_after_import_inherits_no_dotenv_key(
        self, import_report: dict
    ) -> None:
        # Arrange
        dotenv_keys = set(FAKE_KEYS) | {"SCITEX_DIR"}
        # Act
        leaked = set(import_report["child_keys"]) & dotenv_keys
        # Assert
        assert leaked == set()


class TestReadDotenv:
    """read_dotenv returns a mapping and never touches os.environ."""

    def test_explicit_path_returns_mapping(
        self, home_with_dotenv: Dict[str, Path]
    ) -> None:
        # Arrange
        path = home_with_dotenv["home"] / ".env"
        # Act
        mapping = read_dotenv(path)
        # Assert
        assert mapping == {
            **{key: FAKE_VALUE for key in FAKE_KEYS},
            "SCITEX_DIR": str(home_with_dotenv["scitex_dir"]),
        }

    def test_explicit_path_leaves_environ_unchanged(
        self, inside_fake_home: Dict[str, Path]
    ) -> None:
        # Arrange
        before = dict(os.environ)
        # Act
        read_dotenv(inside_fake_home["home"] / ".env")
        # Assert
        assert dict(os.environ) == before

    def test_search_falls_back_to_home_dotenv(
        self, inside_fake_home: Dict[str, Path]
    ) -> None:
        # Arrange
        expected = FAKE_VALUE
        # Act
        mapping = read_dotenv()
        # Assert
        assert mapping.get("FAKE_DB_PASSWORD") == expected

    def test_search_without_any_file_returns_empty_dict(
        self, tmp_path: Path, env_var_guard: None, cwd_guard: None
    ) -> None:
        # Arrange
        os.environ["HOME"] = str(tmp_path)
        os.chdir(tmp_path)
        # Act
        mapping = read_dotenv()
        # Assert
        assert mapping == {}

    def test_walk_up_closest_file_wins(self, tmp_path: Path, cwd_guard: None) -> None:
        # Arrange
        leaf = tmp_path / "leaf"
        leaf.mkdir()
        (tmp_path / ".env").write_text("SHARED=from_root\nROOT_ONLY=root\n")
        (leaf / ".env").write_text("SHARED=from_leaf\n")
        os.chdir(leaf)
        # Act
        mapping = read_dotenv(walk_up=True, stop_at=tmp_path)
        # Assert
        assert mapping == {"SHARED": "from_leaf", "ROOT_ONLY": "root"}

    def test_missing_explicit_path_raises(self, tmp_path: Path) -> None:
        # Arrange
        missing = tmp_path / "absent.env"
        # Act
        call = lambda: read_dotenv(missing)  # noqa: E731
        # Assert
        with pytest.raises(FileNotFoundError):
            call()

    def test_directory_as_explicit_path_raises(self, tmp_path: Path) -> None:
        # Arrange
        directory = tmp_path
        # Act
        call = lambda: read_dotenv(directory)  # noqa: E731
        # Assert
        with pytest.raises(IsADirectoryError):
            call()


class TestLoadDotenvIsExplicitAndScoped:
    """load_dotenv exports only what the caller names."""

    def test_named_key_is_exported(self, inside_fake_home: Dict[str, Path]) -> None:
        # Arrange
        path = inside_fake_home["home"] / ".env"
        # Act
        load_dotenv(path, keys=["SCITEX_FAKE_TOKEN"])
        # Assert
        assert os.environ.get("SCITEX_FAKE_TOKEN") == FAKE_VALUE

    def test_unnamed_keys_are_not_exported(
        self, inside_fake_home: Dict[str, Path]
    ) -> None:
        # Arrange
        path = inside_fake_home["home"] / ".env"
        # Act
        load_dotenv(path, keys=["SCITEX_FAKE_TOKEN"])
        # Assert
        assert {"FAKE_SERVICE_API_KEY", "FAKE_DB_PASSWORD"} & set(os.environ) == set()

    def test_returns_true_when_file_parsed(
        self, inside_fake_home: Dict[str, Path]
    ) -> None:
        # Arrange
        path = inside_fake_home["home"] / ".env"
        # Act
        loaded = load_dotenv(path, keys=["SCITEX_FAKE_TOKEN"])
        # Assert
        assert loaded is True

    def test_without_keys_warns(self, inside_fake_home: Dict[str, Path]) -> None:
        # Arrange
        path = inside_fake_home["home"] / ".env"
        # Act
        call = lambda: load_dotenv(path)  # noqa: E731
        # Assert
        with pytest.warns(DeprecationWarning, match="keys="):
            call()

    def test_single_string_keys_is_rejected(
        self, inside_fake_home: Dict[str, Path]
    ) -> None:
        # Arrange
        path = inside_fake_home["home"] / ".env"
        # Act
        call = lambda: load_dotenv(path, keys="FAKE_DB_PASSWORD")  # noqa: E731
        # Assert
        with pytest.raises(TypeError):
            call()

    def test_missing_explicit_path_raises(self, tmp_path: Path) -> None:
        # Arrange
        missing = tmp_path / "absent.env"
        # Act
        call = lambda: load_dotenv(missing, keys=["X"])  # noqa: E731
        # Assert
        with pytest.raises(FileNotFoundError):
            call()

    def test_process_env_still_wins(self, inside_fake_home: Dict[str, Path]) -> None:
        # Arrange
        os.environ["FAKE_DB_PASSWORD"] = "from_shell"
        # Act
        load_dotenv(inside_fake_home["home"] / ".env", keys=["FAKE_DB_PASSWORD"])
        # Assert
        assert os.environ["FAKE_DB_PASSWORD"] == "from_shell"


class TestResolversDoNotMutateEnviron:
    """get_scitex_dir / ScitexPaths / ScitexConfig read without exporting."""

    def test_get_scitex_dir_ignores_dotenv_value(
        self, inside_fake_home: Dict[str, Path]
    ) -> None:
        # Arrange
        expected = inside_fake_home["home"] / ".scitex"
        # Act
        result = get_scitex_dir()
        # Assert
        assert result == expected

    def test_get_scitex_dir_leaves_environ_unchanged(
        self, inside_fake_home: Dict[str, Path]
    ) -> None:
        # Arrange
        before = dict(os.environ)
        # Act
        get_scitex_dir()
        # Assert
        assert dict(os.environ) == before

    def test_process_scitex_dir_beats_dotenv(
        self, inside_fake_home: Dict[str, Path], tmp_path: Path
    ) -> None:
        # Arrange
        os.environ["SCITEX_DIR"] = str(tmp_path / "from-process")
        # Act
        result = get_scitex_dir()
        # Assert
        assert result == tmp_path / "from-process"

    def test_scitex_paths_resolves_base_on_first_use(
        self, tmp_path: Path, env_var_guard: None
    ) -> None:
        # Arrange
        os.environ["SCITEX_DIR"] = str(tmp_path / "at-construction")
        paths = ScitexPaths()
        os.environ["SCITEX_DIR"] = str(tmp_path / "at-first-use")
        # Act
        base = paths.base
        # Assert
        assert base == tmp_path / "at-first-use"

    def test_scitex_paths_caches_resolved_base(
        self, tmp_path: Path, env_var_guard: None
    ) -> None:
        # Arrange
        os.environ["SCITEX_DIR"] = str(tmp_path / "first")
        paths = ScitexPaths()
        first = paths.base
        os.environ["SCITEX_DIR"] = str(tmp_path / "later")
        # Act
        second = paths.base
        # Assert
        assert second == first

    def test_scitex_config_construction_leaves_environ_unchanged(
        self, inside_fake_home: Dict[str, Path]
    ) -> None:
        # Arrange
        before = dict(os.environ)
        # Act
        ScitexConfig()
        # Assert
        assert dict(os.environ) == before

    def test_scitex_config_ignores_dotenv_without_opt_in(
        self, inside_fake_home: Dict[str, Path]
    ) -> None:
        # Arrange
        config = ScitexConfig()
        # Act
        value = config.resolve("fake.token")
        # Assert
        assert value is None

    def test_scitex_config_explicit_env_layer_resolves(
        self, inside_fake_home: Dict[str, Path]
    ) -> None:
        # Arrange
        config = ScitexConfig(env=read_dotenv(inside_fake_home["home"] / ".env"))
        # Act
        value = config.resolve("fake.token")
        # Assert
        assert value == FAKE_VALUE

    def test_scitex_config_explicit_env_layer_exports_nothing(
        self, inside_fake_home: Dict[str, Path]
    ) -> None:
        # Arrange
        before = dict(os.environ)
        # Act
        ScitexConfig(env=read_dotenv(inside_fake_home["home"] / ".env"))
        # Assert
        assert dict(os.environ) == before

    def test_scitex_config_process_env_beats_explicit_env_layer(
        self, inside_fake_home: Dict[str, Path]
    ) -> None:
        # Arrange
        os.environ["SCITEX_FAKE_TOKEN"] = "from_shell"
        config = ScitexConfig(env=read_dotenv(inside_fake_home["home"] / ".env"))
        # Act
        value = config.resolve("fake.token")
        # Assert
        assert value == "from_shell"


if __name__ == "__main__":
    pytest.main([os.path.abspath(__file__), "-v"])

# EOF

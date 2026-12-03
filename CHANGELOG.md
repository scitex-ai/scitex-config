# Changelog

All notable changes to `scitex-config` are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.4.2] - 2026-12-03

### Behaviour change: `get_scitex_dir()` no longer reads `.env`

SciTeX packages do not read `.env` files (operator ruling, 2026-12-02).
Settings come from the process environment or from
`{~,<project-root>}/.scitex/`. 0.4.0 kept one exception: `get_scitex_dir()`
(and so `ScitexPaths`/`get_paths()`) read `SCITEX_DIR` from `./.env` or
`$HOME/.env` when the variable was not exported. That layer is gone; the
precedence is now direct value -> `$SCITEX_DIR` -> `~/.scitex`. If you set
`SCITEX_DIR` only in a `.env`, export it in your shell instead.
`read_dotenv()` and `load_dotenv(keys=[...])` stay as explicit helpers for
your own scripts.

## [0.4.1] - 2026-11-28

### Fixed

- `local_state.runtime_path()` no longer raises `FileExistsError` when a
  component of the state path is a symlink whose target does not exist yet
  (e.g. `~/.scitex/cloud -> ~/.scitex-state/cloud`). It creates the link's
  target, so the link works afterwards. A regular file or a link to a file in
  the directory's place still raises.

## [0.4.0] - 2026-11-28

### Behaviour change: no `.env` is loaded implicitly (security, #47)

Importing `scitex_config` (and therefore `import scitex`) used to copy every
key of `./.env` or `$HOME/.env`, credentials included, into `os.environ`, so
every subprocess the process started inherited them. The chain was
`ScitexPaths()` -> `get_scitex_dir()` -> `load_dotenv()`. `ScitexConfig()` did
the same on construction. Since 0.4.0:

- Importing the package, constructing `ScitexPaths`/`ScitexConfig`, and
  calling `get_paths()`/`get_config()` never write to `os.environ`, and
  importing reads no `.env` file.
- `get_scitex_dir()` keeps its documented precedence
  (direct -> `$SCITEX_DIR` -> `.env` -> `~/.scitex`). The `.env` layer reads
  only `SCITEX_DIR`, and only when the function is called. `ScitexPaths`
  resolves its base directory on first use instead of in `__init__`.
- `ScitexConfig()` no longer reads `.env`. To use one, pass it explicitly:
  `ScitexConfig(env=read_dotenv())`. Process env still wins. `load_yaml()`
  accepts the same `env=` mapping.

**Migration:** code that relied on `.env` values appearing in `os.environ`
after `import scitex` must now ask for them explicitly:
`read_dotenv(path).get("NAME")` for a lookup, or
`load_dotenv(path, keys=["NAME"])` to export named keys.

### Added

- `read_dotenv(dotenv_path=None, *, walk_up=False, stop_at=None) -> dict`
  parses `.env` file(s) with the same search order as `load_dotenv` and
  returns a new dict. It never touches `os.environ`.
- `load_dotenv(..., keys=[...])` exports only the named variables.

### Changed

- `load_dotenv()` without `keys=` still exports every variable but emits a
  `DeprecationWarning`. `keys` given as a single string raises `TypeError`.
- An explicit `dotenv_path` that does not exist now raises
  `FileNotFoundError` in `load_dotenv` and `read_dotenv`. It used to return
  `False` silently. A directory raises `IsADirectoryError`. A search with no
  path still returns `False` (`load_dotenv`) or `{}` (`read_dotenv`) when
  no file is found.

### Fixed

- Includes the 0.3.12 environment-diagnostics fix below. The v0.3.12 tag
  was never published to PyPI because its release run failed on a runner
  without apptainer.

## [0.3.12] - 2026-11-16

### Fixed

- Apply loaded environment settings before emitting loader diagnostics, so a
  fresh process honors its configured logging level from the first message.
  Standalone parsing/loading messages, values and counts remain available.

## [0.3.11] - 2026-11-15

### Fixed

- Render configuration-resolution report values as text after masking, so
  lists, dictionaries and missing values do not raise formatting errors and
  booleans retain their readable names. Resolution values and masking stay unchanged.

## [0.3.10] - 2026-11-14

### Fixed

- Defer logging initialization until a loader emits a message or an explicit
  configuration-resolution report is requested. Plain imports, value
  resolution and successful dotenv parsing no longer initialize logging.
  Preserve requested diagnostics and report output.

## [0.3.9] - 2026-11-12

### Fixed

- Render the environment prefix as a code literal in both constructor docstrings, so downstream Sphinx builds do not interpret it as an unresolved link. Configuration behavior is unchanged.

## [0.3.8] - 2026-11-12

### Fixed

- Require PyYAML 6.0.2 or newer so minimum dependency resolution does not
  select obsolete releases that cannot build on supported Python versions.
- Correct README and shipped skill examples for dictionary configuration,
  explicit YAML paths, direct values, environment names and default caching.
  Document the actual mandatory dependencies and built-in dotenv parser.

### Changed

- Admit release jobs through the shared organization CPU policy, validate tag
  inputs as data, require main ancestry and pin publishing helpers to the
  source revision used by the build. Preserve verified-image, full test,
  entry-point and OIDC publication gates.
- Supersede only older pull-request checks; retain protected-branch runs.

## [0.3.7] - 2026-10-02

### Fixed

- Keep explicitly requested resolution reports visible independently of the
  diagnostic threshold and PrintCapture; preserve masking, values and returns.
- Use Logger 0.2.2 for unconditional PlainConsole results. Declare Python 3.10
  or newer to match the required Logger's actual interpreter support.

### Changed

- Require the published Dev 0.62.1 contributor auditor.
- Verify the release image digest and use owned scratch, complete declared
  dependencies and the original full Config suite before publishing.

## [0.3.1]

- Initial CHANGELOG entry — see git log for prior history.

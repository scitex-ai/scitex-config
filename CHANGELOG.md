# Changelog

All notable changes to `scitex-config` are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.3.13] - 2026-11-28

### Fixed

- `local_state.runtime_path()` no longer raises `FileExistsError` when a
  component of the state path is a symlink whose target does not exist yet
  (e.g. `~/.scitex/cloud -> ~/.scitex-state/cloud`). It creates the link's
  target, so the link works afterwards. A regular file or a link to a file in
  the directory's place still raises.
- 0.3.12 was tagged but never published (its qualification run had no
  apptainer runner); 0.3.13 carries its environment-diagnostics fix to PyPI.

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

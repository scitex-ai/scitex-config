# scitex-config

<p align="center">
  <a href="https://scitex.ai">
    <img src="docs/scitex-icon-navy-inverted.png" alt="SciTeX" width="80">
  </a>
</p>

<p align="center"><b>Configuration + path management with `direct → yaml → env → default` priority cascade.</b></p>

<p align="center">
  <a href="https://scitex-config.readthedocs.io/">Full Documentation</a> · <code>uv pip install scitex-config[all]</code>
</p>

<!-- scitex-badges:start -->
<p align="center">
  <a href="https://pypi.org/project/scitex-config/"><img src="https://img.shields.io/pypi/v/scitex-config?label=pypi" alt="pypi"></a>
  <a href="https://pypi.org/project/scitex-config/"><img src="https://img.shields.io/pypi/pyversions/scitex-config?label=python" alt="python"></a>
  <a href="https://scitex-config.readthedocs.io/en/latest/"><img src="https://img.shields.io/readthedocs/scitex-config?label=docs" alt="docs"></a>
</p>
<p align="center">
  <a href="https://github.com/ywatanabe1989/scitex-config/actions/workflows/test.yml"><img src="https://img.shields.io/github/actions/workflow/status/ywatanabe1989/scitex-config/test.yml?branch=develop&label=tests" alt="tests"></a>
  <a href="https://github.com/ywatanabe1989/scitex-config/actions/workflows/import-smoke-on-ubuntu-py3-12.yml"><img src="https://img.shields.io/github/actions/workflow/status/ywatanabe1989/scitex-config/import-smoke-on-ubuntu-py3-12.yml?branch=develop&label=install-check" alt="install-check"></a>
  <a href="https://github.com/ywatanabe1989/scitex-config/actions/workflows/scitex-dev-quality-audit-on-ubuntu-latest.yml"><img src="https://img.shields.io/github/actions/workflow/status/ywatanabe1989/scitex-config/scitex-dev-quality-audit-on-ubuntu-latest.yml?branch=develop&label=quality" alt="quality"></a>
  <a href="https://codecov.io/gh/ywatanabe1989/scitex-config"><img src="https://img.shields.io/codecov/c/github/ywatanabe1989/scitex-config/develop?label=cov" alt="cov"></a>
</p>
<!-- scitex-badges:end -->

---

## Problem and Solution

| # | Problem | Solution |
|---|---------|----------|
| 1 | **Config values come from many sources** (CLI flags, YAML files, env vars, hard-coded defaults) and ad-hoc precedence rules drift between scripts. | **`PriorityConfig.resolve()`** enforces a single `direct → yaml → env → default` cascade with a resolution log. |
| 2 | **Runtime directories** (cache, logs, sessions) get hardcoded to `~/.cache/<pkg>/` and ignore the user's `$SCITEX_DIR`. | `get_paths()` / `ScitexPaths` roots directories at **$SCITEX_DIR**; `_ecosystem.local_state.runtime_path()` resolves per-package `<pkg>/runtime/` paths canonically. |
| 3 | **`.env` loading** is reinvented per project (cwd-only, no walk-up, silent override of process env). | **`read_dotenv(walk_up=True)`** walks parents to `$HOME` and returns a dict without touching `os.environ`; **`load_dotenv(keys=[...])`** is the explicit opt-in that exports only the named keys and never overrides existing process env. Importing the package reads no `.env`. |

## Quick Start

```python
import scitex_config as cfg

config = cfg.get_config()
log_level = config.resolve("logging.level", default="INFO")

paths = cfg.get_paths()
print(paths.cache)            # ~/.scitex/cache

# SciTeX-ecosystem packages: use the per-package state resolver
from scitex_config._ecosystem import local_state
log_path = local_state.runtime_path("hpc", "dispatch.log")
print(log_path)               # ~/.scitex/hpc/runtime/dispatch.log
```

## Demo

```mermaid
flowchart LR
    D[direct_val=cli_arg] -->|wins if not None| R[ScitexConfig.resolve]
    Y["yaml: config/app.yaml<br/>database.url"] -->|2nd| R
    E["env: SCITEX_DATABASE_URL"] -->|3rd| R
    F["default='postgresql://localhost/dev'"] -->|fallback| R
    R --> V["resolved value"]
```

<p align="center"><sub><b>Figure 1.</b> Demo. Priority cascade: direct argument wins, then YAML, then env var, then default.</sub></p>

## Installation

```bash
uv pip install "scitex-config[all]"
```

<details>
<summary><strong>Extras</strong></summary>

| Extra | Enables |
|-------|---------|
| `all` | Everything below (`dev` + `docs`) |
| `dev` | Test/lint tools (`pytest`, `ruff`, `scitex-dev`) |
| `docs` | Sphinx build (`sphinx`, theme/parser extensions) |

</details>

## Architecture

```mermaid
flowchart LR
    SRC[direct / dictionary / env / default] --> PC[PriorityConfig.resolve]
    PC --> VAL[resolved value]
    PC --> LOG[resolution log]
    ENV[.env files] -->|read_dotenv: dict| SC
    ENV -.->|explicit load_dotenv keys| OSenv[os.environ]
    OSenv --> PC
    YAML[default.yaml or explicit YAML] --> SC[ScitexConfig]
    SC --> VAL
```

<p align="center"><sub><b>Figure 2.</b> Architecture. PriorityConfig resolves dictionary inputs; ScitexConfig supplies YAML-backed dotted-path reads.</sub></p>

## 1 Interfaces

<details open>
<summary><strong>Python API</strong></summary>

<br>

```python
import scitex_config as cfg

# YAML-based (recommended)
config = cfg.get_config()
print(config.get("logging.level", default="INFO"))
log_level = config.resolve("logging.level", default="INFO")

# Path resolution
paths = cfg.get_paths()
paths.function_cache       # ~/.scitex/cache/function/...

# Explicit YAML file; nested keys use dot notation.
config = cfg.ScitexConfig(config_path="config/app.yaml")
db_url = config.resolve(
    "database.url",
    direct_val=None,  # pass an explicit override here when supplied
    default="postgresql://localhost/dev",
)

# Dictionary primitive: direct > dictionary > environment > default.
pc = cfg.PriorityConfig(config_dict={"port": 8000}, env_prefix="APP_")
port = pc.resolve("port", direct_val=None, default=3000, type=int)
```

</details>

## Status

Standalone fork of `scitex.config`. Core deps are `PyYAML` + `scitex-logging`. The umbrella
package's `scitex.config` import path is preserved via a `sys.modules`-alias
bridge.

## Part of SciTeX

`scitex-config` is part of [**SciTeX**](https://scitex.ai). Install via
the umbrella with `pip install scitex[config]` to use as
`scitex.config` (Python) or `scitex config ...` (CLI).

>Four Freedoms for Scientific Research
>
>0. The freedom to **run** your research anywhere — your machine, your terms.
>1. The freedom to **study** how every step works — from raw data to final manuscript.
>2. The freedom to **redistribute** your workflows, not just your papers.
>3. The freedom to **modify** any module and share improvements with the community.
>
>AGPL-3.0 — because we believe research infrastructure deserves the same freedoms as the software it runs on.

## License

AGPL-3.0-only (see [LICENSE](./LICENSE)).

---

<p align="center">
  <a href="https://scitex.ai" target="_blank"><img src="docs/scitex-icon-navy-inverted.png" alt="SciTeX" width="40"/></a>
</p>

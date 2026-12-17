# Decisions

Architecture decision log. Each entry records context, decision and consequences.
Add new entries at the end; mark replaced entries as `Superseded by ADR-NNN`.

## Verified CKAN 2.12.1 facts

Checked on 2026-11-02 while setting up Issue #1.

| Fact | Value | Source |
|---|---|---|
| Python requirement | `python_requires >= 3.10`; classifiers 3.10 to 3.12 | [ckan-2.12.1 setup.cfg](https://raw.githubusercontent.com/ckan/ckan/ckan-2.12.1/setup.cfg) |
| Supported Python range (docs) | CKAN 2.12 supports Python 3.10 to 3.14 | [installing/index.rst](https://github.com/ckan/ckan/blob/master/doc/maintaining/installing/index.rst) |
| PostgreSQL | 12 or newer | [Install from source (2.12)](https://docs.ckan.org/en/2.12/maintaining/installing/install-from-source.html) |
| CKAN's own CI services | `postgres:14`, `redis:7`, Python 3.10 | [ckan-2.12.1 pytest.yml](https://github.com/ckan/ckan/blob/ckan-2.12.1/.github/workflows/pytest.yml) |
| Core pins | Flask 3.1.3, Jinja2 3.1.6, webassets 3.0.0, SQLAlchemy 2.0.51; dev: pytest 9.1.1, pytest-cov 7.1.0 | [requirements.in](https://raw.githubusercontent.com/ckan/ckan/ckan-2.12.1/requirements.in), dev-requirements.txt |
| pytest plugin | CKAN core registers `ckan.tests.pytest_ckan.ckan_setup` and `.fixtures` as `pytest11` entry points | ckan-2.12.1 setup.cfg |
| Extension template | `contrib/cookiecutter/ckan_extension`: pyproject.toml, minimal setup.cfg/setup.py, test.ini, IConfigurer plugin, CI workflow | [cookiecutter at ckan-2.12.1](https://github.com/ckan/ckan/tree/ckan-2.12.1/contrib/cookiecutter/ckan_extension) |
| Dev image | `ckan/ckan-dev:2.12.1` (same digest as `2.12` and `2.12.1-py3.14`: `sha256:4f21dd73d19039cc91a43ed98635b91b31219de070d21161a380fc0829a971d0`) | [Docker Hub tags](https://hub.docker.com/v2/repositories/ckan/ckan-dev/tags?name=2.12) |
| Dev image internals | Debian `python:3.14-slim-bookworm`; CKAN source `/srv/app/src/ckan`; `SRC_EXTENSIONS_DIR=/srv/app/src_extensions`; runs as `ckan`; writes `TEST_CKAN_*` into `test-core.ini` at start-up; has `curl` | [ckan-docker-base/ckan-2.12](https://github.com/ckan/ckan-docker-base/tree/main/ckan-2.12) |
| Solr image | `ckan/ckan-solr:2.12-solr9` | Docker Hub |
| CI Postgres image | `ckan/ckan-postgres-dev:2.12` (`ckan_default`/`pass`, db `ckan_test`, base `postgres:15-alpine`) | [ckan-postgres-dev](https://github.com/ckan/ckan-postgres-dev) |
| Webassets loader | Reads `webassets.yaml` or `webassets.yml` from the `add_resource` directory; bundles named `<library>/<bundle>` | ckan-2.12.1 `ckan/lib/webassets_tools.py` |
| Template paths | Final search list in `config["computed_template_paths"]` | ckan-2.12.1 `ckan/config/environment.py` |
| Public paths | `add_public_directory` appends to `config["plugin_public_paths"]` (a list); `extra_public_paths` holds only the configured value; Flask serves both | ckan-2.12.1 `ckan/plugins/toolkit.py`, `ckan/config/middleware/flask_app.py` (read in the running container) |
| ruff | 0.17.3 (latest at setup time) | [PyPI](https://pypi.org/pypi/ruff/json) |

---

## ADR-001: Packaging follows the CKAN 2.12.1 cookiecutter

- Date: 2026-11-02. Status: Accepted.
- Context: CKAN 2.12.1 ships an official extension template. Older AuScope
  extensions keep all metadata in `setup.cfg`.
- Decision: `pyproject.toml` holds all metadata and the `ckan.plugins` entry point.
  `setup.cfg` keeps only `packages`, `namespace_packages`, `include_package_data`,
  the Babel extractor and catalogue sections. `setup.py` keeps only
  `message_extractors`.
- Consequences: matches the target version's template. Babel config cannot move to
  `pyproject.toml` yet. setuptools 84.2.1 prints a deprecation warning for
  `namespace_packages` but builds the wheel; the line is kept because CKAN's
  template and the other `ckanext-*` packages use the same namespace mechanism.

## ADR-002: Names

- Date: 2026-11-02. Status: Accepted.
- Decision: distribution `ckanext-auscope-core`, import package
  `ckanext.auscope_core`, plugin `auscope_core`, class `AuscopeCorePlugin` in
  `ckanext/auscope_core/plugin.py`.

## ADR-003: Python version range

- Date: 2026-11-02. Status: Accepted.
- Decision: `requires-python = ">=3.10"` (CKAN 2.12.1 `python_requires`).
  Classifiers list 3.10 to 3.14 as documented for CKAN 2.12.
- Consequences: only Python 3.14 (dev image) and 3.12 (local wheel build) have been
  exercised. Other versions are declared, not tested.

## ADR-004: No runtime dependencies

- Date: 2026-11-02. Status: Accepted.
- Decision: `dependencies = []`; `requirements.txt` contains only a comment. CKAN is
  not declared as a dependency (CKAN extension convention: the host installs CKAN).
  Build backend `setuptools>=64`, the first version with PEP 660 editable installs.

## ADR-005: Tests use CKAN core's pytest plugin

- Date: 2026-11-02. Status: Accepted.
- Decision: no `pytest-ckan`; CKAN 2.12.1 registers its pytest plugin itself. pytest
  and pytest-cov come from CKAN's dev requirements, preinstalled in `ckan/ckan-dev`.
  `dev-requirements.txt` pins only `ruff==0.17.3`.

## ADR-006: test.ini path

- Date: 2026-11-02. Status: Accepted.
- Decision: `use = config:../../src/ckan/test-core.ini`, which resolves when the
  repository is mounted at `/srv/app/src_extensions/ckanext-auscope-core` in the
  `ckan-dev` container. CI rewrites it to the absolute path with `sed`, as the
  cookiecutter workflow does. Source installs edit the line (README).

## ADR-007: Minimal plugin

- Date: 2026-11-02. Status: Partly superseded by ADR-022 (templates). The
  empty-directory wheel gap is fixed for `templates/` and `public/`, which now hold
  real files; `i18n/` still holds only `.gitkeep`.
- Context: Issue #1 is the skeleton only; styling, branding and UI are separate
  issues.
- Decision: implement only `IConfigurer`. No template overrides, helpers or
  blueprints. `templates/`, `public/` and `i18n/` contain `.gitkeep` only.
- Consequences: enabling the plugin does not change the UI. Empty directories are
  not packaged into a wheel (only editable installs have them). A non-editable
  install with these directories missing has not been tested; the issue goes away
  once the directories hold real files.

## ADR-008: Placeholder Webassets bundles

- Date: 2026-11-02. Status: Superseded by ADR-022.
- Decision: `assets/webassets.yml` defines `auscope_core-css` and `auscope_core-js`,
  each pointing to a comment-only file. No template includes them.
- Consequences: establishes the bundle naming convention (`auscope_core/<bundle>`)
  and avoids an empty YAML file.

## ADR-009: Docker/Podman development environment

- Date: 2026-11-02. Status: Accepted.
- Decision: root `docker-compose.yml` (project name `ckanext-auscope-core`, no
  `container_name`, fully qualified image names for Podman):
  `docker.io/ckan/ckan-dev:2.12.1` via `docker/ckan/Dockerfile.dev`,
  `docker.io/library/postgres:15-alpine` (same major as `ckan-postgres-dev:2.12`;
  CKAN needs 12+), `docker.io/ckan/ckan-solr:2.12-solr9`,
  `docker.io/library/redis:7-alpine` (CKAN CI uses Redis 7). The extension is
  installed editable at build time and bind-mounted at runtime. Images are pinned by
  tag; the ckan-dev digest is recorded above.
- Consequences: works with `docker compose` and `podman compose` (verified with
  Podman 6.0.2). No database, Solr or Redis ports are published. Avoids the
  reference repositories' fixed container names, which collide between stacks.

## ADR-010: Plugin list and order

- Date: 2026-11-02. Status: Accepted.
- Decision: dev env uses
  `CKAN__PLUGINS="auscope_core image_view text_view datatables_view envvars"`.
  `datastore` is dropped from the image default so no datastore database is needed.
  `envvars` is last, as its README requires. Consumers list their
  repository-specific plugin before `auscope_core`, because earlier plugins take
  template priority.

## ADR-011: License not set

- Date: 2026-11-02. Status: Open.
- Context: the repository has no LICENSE and none was specified. CKAN and the
  reference extensions use AGPL.
- Decision: no LICENSE file, no `license` field, no license classifier, no
  `include LICENSE` in MANIFEST.in until maintainers choose a license.

## ADR-012: CI workflow

- Date: 2026-11-02. Status: Accepted (verified 2026-11-03).
- Decision: `.github/workflows/test.yml` adapted from the cookiecutter: tests in
  `ckan/ckan-dev:2.12.1` with `options: --user root` (the image user `ckan` cannot
  `pip install`), services `ckan-solr:2.12-solr9`, `ckan-postgres-dev:2.12`,
  `redis:7`; lint with `astral-sh/ruff-action@v3` pinned to ruff 0.17.3.
- Consequences: the YAML parses locally and the same test commands pass in the dev
  container. GitHub Actions run 41433780892 passed both `lint` and `test`, including
  non-editable installation verification, on PR #7.

## ADR-013: AI documentation layout

- Date: 2026-11-02. Status: Accepted.
- Decision: `AGENTS.md` is canonical. `.kiro/steering/*.md` are short and point to
  `AGENTS.md` and `docs/` instead of repeating rules.

## ADR-014: Line endings

- Date: 2026-11-02. Status: Accepted.
- Decision: `.gitattributes` forces LF for `*.sh`, `Dockerfile*`, `*.yml`, `*.yaml`
  and `*.ini`, so scripts run in Linux containers when checked out on Windows.

## ADR-015: Assumptions

- Date: 2026-11-02. Status: Accepted.
- Author name `AuScope`; version `0.1.0`.
- `.env.example` values are throwaway local-development placeholders.
- Dev and test runs use physically separate Solr services and named volumes.
- The PIDINST reference repository was only partly inspected (its compose file
  could not be read).
- CI is verified on GitHub Actions (ADR-012). Only Python 3.14 and 3.12 were
  exercised (ADR-003).

---

## Verification record: Issue #1 (2026-11-02)

Environment: Windows, Python 3.12.5, Podman 6.0.2 (WSL machine), Docker Compose
v2.39.2 as the Podman compose provider. `docker` itself is not installed.

Local (venv with ruff 0.17.3, PyYAML):

| Command | Result |
|---|---|
| `python -m pip wheel --no-deps -w %TEMP%\acore-dist .` | `Successfully built ckanext-auscope-core` (`ckanext_auscope_core-0.1.0-py3-none-any.whl`); setuptools 84.2.1 `namespace_packages` deprecation warning |
| Wheel listing | contains `plugin.py`, `assets/webassets.yml`, css/js files, tests; `entry_points.txt`: `[ckan.plugins] auscope_core = ckanext.auscope_core.plugin:AuscopeCorePlugin` |
| `ruff check .` | `All checks passed!` |
| `yaml.safe_load` of workflow and compose file | `yaml ok` |

Container (CKAN 2.12.1):

| Command | Result |
|---|---|
| `podman compose config` | parsed without errors |
| `podman compose up -d --build` | exit 0; all four services started; `ckan-dev` healthcheck `healthy` |
| `GET http://localhost:5000/api/3/action/status_show` | `ckan_version: 2.12.1`; `extensions: [auscope_core, image_view, text_view, datatables_view, envvars]` |
| `GET http://localhost:5000/` | HTTP 200 |
| `pip show ckanext-auscope-core` (in container) | Version 0.1.0, editable project location `/srv/app/src_extensions/ckanext-auscope-core`; Python 3.14.10 |
| `ckan -c test.ini db init` | `Upgrading DB: SUCCESS` |
| `pytest --ckan-ini=test.ini -p no:cacheprovider -v ckanext/auscope_core` (first run) | 1 failed, 6 passed: `test_public_directory_registered` read `extra_public_paths`, which does not hold plugin dirs in 2.12.1. Test fixed to read `plugin_public_paths`. |
| same command (after fix) | `7 passed in 7.44s` (pytest 9.1.1, plugins include `ckan-2.12.1`, `cov-7.1.0`) |
| `podman compose down` | containers and network removed; volumes kept |

Not verified: the GitHub Actions workflow; Python 3.10, 3.11 and 3.13; installation
into a non-Docker CKAN source install; `docker` (as opposed to Podman) runs.

## ADR-016: Isolate automated tests from development Solr

- Date: 2026-11-02. Status: Accepted.
- Context: CKAN test fixtures clear the configured Solr core. Pointing tests at the
  development service could destroy a developer's search index.
- Decision: Compose runs a dedicated `solr-test` service with its own named volume,
  `.env.example` sets `TEST_CKAN_SOLR_URL` to that service, and `test.ini` explicitly
  overrides `solr_url` with it. The explicit override also protects commands that
  bypass the image's start script. CI rewrites the hostname to its test-only `solr`
  service.
- Consequences: the local stack runs a second Solr container, trading some memory
  and disk use for hard isolation of development data.
- Amended by ADR-019: inside Compose the `test.ini` override alone does not take
  effect, because `CKAN_SOLR_URL` overrides it.

## ADR-017: Quote PostgreSQL init values through psql variables

- Date: 2026-11-02. Status: Accepted.
- Decision: pass the CKAN role and password with `psql --set`, then interpolate them
  with psql's identifier (`:"name"`) and literal (`:'name'`) quoting. Shell argument
  arrays remain responsible for database names.
- Consequences: quotes, dollar signs and other special characters cannot break or
  inject SQL. URI-reserved characters must separately be percent-encoded in CKAN's
  SQLAlchemy connection URLs.

## ADR-018: Verify the non-editable distribution

- Date: 2026-11-02. Status: Accepted.
- Decision: graft all four runtime resource directories into the source manifest.
  CI uses `pip install .`, then loads the installed CKAN entry point and checks the
  asset, i18n, public and template directories from `/tmp`, outside the checkout.
  pytest also runs from `/tmp` with `--pyargs` so it exercises the installed wheel
  rather than importing the source checkout.
- Consequences: empty resource directories (currently represented by tracked
  placeholders) and Webassets definitions are present in wheel installations, not
  only editable source installs.

---

## Verification record: Issue #1 review fixes (2026-11-02)

Environment: Windows host, Podman 6.0.2, CKAN development image Python 3.14.10.

| Check | Result |
|---|---|
| `podman compose config` and `up -d --build` | Parsed and started `db`, `redis`, `solr`, dedicated `solr-test`, and `ckan-dev` |
| `ruff check .` | `All checks passed!` |
| Workflow and Compose YAML parse | Passed with PyYAML in the CKAN container |
| `pip wheel --no-deps -w dist .` | Built `ckanext_auscope_core-0.1.0-py3-none-any.whl` |
| Non-editable wheel verification from `/tmp` | Entry point loaded from site-packages; assets, i18n, public, templates and `webassets.yml` present |
| PostgreSQL init with special-character test password | Role and both databases created; quote, dollar sign, space and backslash handled without exposing the value |
| `ckan -c test.ini db init` | `Upgrading DB: SUCCESS` |
| Installed-package pytest (`--pyargs ckanext.auscope_core`) | `7 passed, 15 warnings in 6.03s` |
| GitHub Actions run 41433780892 on PR #7 | `lint`: success; `test`: success, including non-editable installation verification |

---

## ADR-019: Run tests through a test-connection wrapper

- Date: 2026-11-09. Status: Accepted.
- Assumption: no GitHub issue exists for this. It is an Issue #1 development
  environment follow-up, so the branch is `feature/1-test-db-isolation`.
- Context: running the documented pytest command in Compose emptied the
  development database (`organization_list` returned `[]` after a run). Read in the
  running `ckan/ckan-dev:2.12.1` container:
  - `/srv/app/src/ckan/ckan/config/environment.py`, `CONFIG_FROM_ENV_VARS` (lines
    81-100) maps `sqlalchemy.url`, `solr_url`, `ckan.redis.url` (and datastore,
    site, storage and SMTP options) to `CKAN_*` variables. `update_config()`
    (line 103) copies every non-empty variable into `config` before plugins load,
    so the variables override every ini file. CKAN's own
    `ckan/tests/config/test_environment.py` states that these take precedence over
    the config file. `ckan/tests/pytest_ckan/ckan_setup.py` builds the test app
    with `make_app`, which runs this code.
  - `.env` sets `CKAN_SQLALCHEMY_URL` (`ckan_default`), `CKAN_SOLR_URL` (`solr`) and
    `CKAN_REDIS_URL` (Redis db 1) in the container. Database, Solr and Redis were
    all affected. ADR-016's `solr_url` in `test.ini` was overridden by
    `CKAN_SOLR_URL`, so it never protected the development Solr core in Compose.
  - `/srv/app/start_ckan_development.sh` (lines 29-36) tries to write the
    `TEST_CKAN_*` values into `test-core.ini`, but in this image the file is owned
    by `ckan-sys` with mode 644 and the script runs as `ckan`. The container log
    shows `PermissionError: [Errno 13] Permission denied:
    '/srv/app/src/ckan/test-core.ini'`, so `test-core.ini` keeps its `localhost`
    defaults. Even when that write succeeds, the `CKAN_*` variables still win.
- Options: (a) `-e CKAN_...=...` flags in the documented command: long, repeats the
  database password in the docs and is easy to drop. (b) a separate Compose test
  service: duplicates the `ckan-dev` definition and adds a second container
  start-up for each run. (c) a small checked-in wrapper script.
- Decision: (c). `docker/ckan/test-env.sh` (POSIX `sh`) exports
  `CKAN_SQLALCHEMY_URL`, `CKAN_SOLR_URL` and `CKAN_REDIS_URL` from the matching
  `TEST_*` variables, then `exec`s its arguments. It exits with an error if a test
  value is unset or equals the development value. README and AGENTS.md run both
  `ckan -c test.ini db init` and pytest through it. `test.ini` keeps its
  `solr_url` override for source installs.
- CI: unchanged. `.github/workflows/test.yml` sets the `CKAN_*` variables to its own
  test-only services (`ckan_test`, a Solr service used only by tests, Redis db 1 in a
  throwaway service), so the variables there already point at test data.
- Consequences: the guard caught a real misconfiguration: the local `.env` (created
  before ADR-016) still had `TEST_CKAN_SOLR_URL=http://solr:8983/solr/ckan`. Older
  `.env` files must copy the current value from `.env.example`. `CKAN_SITE_URL` and
  `CKAN_STORAGE_PATH` still override the test config; the current tests write no
  files, so this was left unchanged.

## Verification record: ADR-019 (2026-11-09)

Environment: Windows host, Podman 6.0.2 with Docker Compose v2.39.2 as provider,
`ckan/ckan-dev:2.12.1` (Python 3.14.10). Commands ran from the repository root with
`podman compose exec -w /srv/app/src_extensions/ckanext-auscope-core ckan-dev`
(abbreviated `exec`). The probe script loaded `test.ini` with `load_config` and
`make_app` and printed the effective database name, `solr_url` and
`ckan.redis.url`.

| Step | Command | Result |
|---|---|---|
| Start | `podman compose up -d --build` | All five services started; `status_show` returned `ckan_version: 2.12.1` with `auscope_core` |
| Root cause | `exec python /tmp/probe_cfg.py` (no wrapper) | `db: ckan_default`, `solr: http://solr:8983/solr/ckan`, `redis: redis://redis:6379/1` |
| Guard, stale `.env` | `exec sh docker/ckan/test-env.sh python /tmp/probe_cfg.py` | `test-env: TEST_CKAN_SOLR_URL equals CKAN_SOLR_URL; refusing to use development data`, exit 1 |
| Guard, missing value | `exec env -u TEST_CKAN_REDIS_URL sh docker/ckan/test-env.sh true` | `test-env: TEST_CKAN_REDIS_URL is not set; see .env.example`, exit 1 |
| Fix `.env` | Set local `TEST_CKAN_SOLR_URL=http://solr-test:8983/solr/ckan` (the `.env.example` value), `podman compose up -d ckan-dev` | Container recreated |
| Wrapper | `exec sh docker/ckan/test-env.sh python /tmp/probe_cfg.py` | `db: ckan_test`, `solr: http://solr-test:8983/solr/ckan`, `redis: redis://redis:6379/2` |
| Seed dev marker | `podman compose exec ckan-dev python /tmp/seed_marker.py seed` (`/srv/app/ckan.ini`, `organization_create` and `package_create`) | `db: ckan_default`; `orgs: ['isolation-marker-org', 'auscope-branding-check']`; `solr hits: 1` |
| Dev Solr before | `curl "http://solr:8983/solr/ckan/select?q=*:*&rows=0"` | `"numFound":4` |
| Test DB init | `exec sh docker/ckan/test-env.sh ckan -c test.ini db init` | `CKAN database version upgraded: base -> 9445ce34fc23 (head)`, `Upgrading DB: SUCCESS`. `ckan_test` had never been initialised, so earlier test runs used `ckan_default` |
| Tests | `exec sh docker/ckan/test-env.sh pytest --ckan-ini=test.ini -p no:cacheprovider -v ckanext/auscope_core` | `7 passed in 9.56s` (2 tests use `clean_db`) |
| Dev marker after | `podman compose exec ckan-dev python /tmp/seed_marker.py check` | `db: ckan_default`; `orgs: ['isolation-marker-org', 'auscope-branding-check']`; `solr hits: 1` |
| Dev Solr after | same `curl` against `solr` | `"numFound":4` (unchanged) |
| Test Solr after | same `curl` against `solr-test` | `"numFound":0` |
| Lint | `ruff check .` (ruff 0.17.3) | `All checks passed!` |
| Stop | `podman compose down` | Containers removed; volumes kept |

The unwrapped pytest command was not re-run, because it would empty the
development database again. CI was not re-run for this change.

---

## ADR-020: One codebase with tiered CKAN compatibility

- Date: 2026-11-03. Status: Accepted.
- Context: RAiD targets CKAN 2.12.1, PIDINST runs CKAN 2.11.4, and the Data and
  Sample repositories currently run CKAN 2.10.1. Shared frontend code should simplify
  upgrades without implying support that has not been tested.
- Decision: CKAN 2.12.1 is the primary target, 2.11.4 is the secondary target, and
  2.10.1 is a legacy target to evaluate during Data/Sample migration. Maintain one
  implementation using shared public CKAN APIs. Introduce version-specific code only
  for a reproduced incompatibility with test coverage. Compatibility is claimed only
  after the full integration suite passes on the exact CKAN version.
- Consequences: current plugin registration, template/public path helpers,
  `CKANConfig` annotation and `webassets.yml` need no compatibility branches. The
  package's Python >=3.10 requirement excludes older Python environments otherwise
  accepted by CKAN 2.10.1 and 2.11.4. CKAN 2.11.4 and 2.10.1 are not yet verified.

## ADR-021: Plain CSS design tokens layered over CKAN `main.css`

- Date: 2026-11-03. Status: Accepted.
- Context: the reference repositories ship a 23 KB legacy `shared_style.css` that
  redefines Bootstrap variables (`--bs-teal`, `--bs-gray`, `--bs-red`) with new
  meanings. CKAN 2.12.1's Bootstrap 5 build reads `--bs-*` variables at runtime.
- Decision: no Sass rebuild and no `ckan.theme` replacement. Brand values are
  `--auscope-*` custom properties on `:root` in `tokens.css` (with `-rgb` triplets
  where Bootstrap needs them). `base.css` assigns them to the `--bs-*` variables of
  the same meaning; `components.css` and `branding.css` cover components with
  Bootstrap variables or hard-coded CKAN colours. No `url()` in the CSS, so no
  `cssrewrite` filter is needed.
- Consequences: no build toolchain; CKAN upgrades only need the targeted selectors
  re-checked. Consumers that change a colour must also change its `-rgb` companion.
  Some CKAN colours not covered (for example `.btn-default`, the activity stream)
  stay CKAN teal until a consumer needs them.

## ADR-022: Bundles and `base.html` inclusion

- Date: 2026-11-03. Status: Accepted. Supersedes ADR-008; partly supersedes ADR-007
  (templates).
- Decision: bundles `auscope_core-tokens` (tokens only) and `auscope_core-css`
  (base, components, branding; `extra.preload: [auscope_core/auscope_core-tokens]`).
  `auscope_core-js` stays registered as a placeholder and is not included. One core
  override, `templates/base.html`, renders `{{ super() }}` in `{% block styles %}`
  and then the named block `auscope_core_styles` with the `auscope_core-css` asset.
- Consequences: shared CSS loads after `main.css`, tokens are emitted once and first,
  and consumers can replace, reduce to tokens only, or drop the shared styles from
  their own `base.html` without a config option. The integration test on the
  rendered link order catches a renamed core `styles` block.

## ADR-023: Logo and favicon defaults only when CKAN defaults are in effect

- Date: 2026-11-03. Status: Accepted.
- Context: CKAN fills in config defaults before plugins' `update_config` runs, and
  CKAN-generated configs (including the dev `/srv/app/ckan.ini`) set
  `ckan.site_logo = /base/images/ckan-logo.png` and
  `ckan.favicon = /base/images/ckan.ico` explicitly.
- Decision: `update_config` replaces `ckan.site_logo` / `ckan.favicon` with
  `/auscope_core/images/auscope-logo.png` / `auscope-favicon.png` only when the value
  equals CKAN's default. Values are compared rather than checking whether the key is
  set. Any other value, including an empty string, is kept.
- Consequences: `IConfigurer` runs in reverse plugin order, so `envvars` (listed last)
  applies `CKAN__SITE_LOGO` / `CKAN__FAVICON` first and the rule leaves them alone;
  sysadmin values from `system_info` are applied later and also win. To keep CKAN's
  logo, set any other path. The rule is idempotent.

## ADR-024: Brand assets included and excluded

- Date: 2026-11-03. Status: Accepted (licensing assumption open).
- Decision: include the AuScope logo, reversed logo and icon (copied unmodified from
  PIDINST, renamed to kebab-case) and a 64×64 favicon derived from the icon. Exclude
  the Calibre fonts (commercial Klim typeface, no redistribution licence found;
  family-name support and system fallbacks are provided instead), the NCRIS logos
  (footer, Issue #3) and the
  homepage hero photos (large content images with unknown credit).
- Assumption: AuScope has authorised use of its logos in this public package. Not yet
  confirmed; confirm with AuScope.
- CSS provenance: the CSS in `assets/css/` is newly written for this package. Only
  colour values and design conventions were taken from the reference
  `shared_style.css`; no rules were copied.
- Consequences: details and checksums are in
  `ckanext/auscope_core/public/auscope_core/ASSETS-LICENSES.md`; a test fails if an
  image has no entry there.

## ADR-025: Accessibility deviations from the legacy CSS

- Date: 2026-11-03. Status: Accepted.
- Decision:
  - Focus outlines are restored. `base.css` has one `:focus-visible` selector per
    CKAN 2.12.1 `outline: 0` rule on a rendered component (including
    `.page-header .nav-tabs li a`, `.navbar-toggler`, `.accordion-button`,
    `.btn-close`), at equal specificity.
  - Prose links are underlined (royal blue on body text is 1.24:1, WCAG 1.4.1). The
    selector is anchored on `.main` (rendered by `page.html` on every page) with
    `:is(p, dd, blockquote, td)` plus `.main .notes li a` and `.site-footer a`. Bare
    `li a` is excluded because facet, nav and action lists are standalone links.
  - The active-nav indicator is royal blue; teal (2.16:1 on white) is decorative only.
  - Danger, success, warning and info keep Bootstrap semantics; the legacy
    white-on-tangerine and white-on-red combinations are not reproduced.
  - Body font size initially became `1rem`, up from CKAN 2.12.1's `0.875rem`;
    ADR-030 later aligned it to the legacy `1.063rem` and relevant control sizes.
  - Dark-surface rule: containers with a primary or primary-hover background set
    `--auscope-focus-ring-color` and `--bs-heading-color` to explicit `var(...)`
    values, never `inherit` (which would give royal blue on royal blue).
- Consequences: `test_theme_css.py` checks token contrast (≥ 4.5 text, ≥ 3.0
  non-text) and these rules statically. Body text is 14 % larger on every CKAN page.

## ADR-026: `/auscope_core/` public namespace

- Date: 2026-11-03. Status: Accepted.
- Decision: shared static files live in `public/auscope_core/` and are served at
  `/auscope_core/...`, with kebab-case names (no spaces or en dashes).
- Consequences: no clash with consumers' existing `/base/images/AuScope Logo*.png`
  files while they migrate.

## ADR-027: Issue #2 branch base

- Date: 2026-11-03, updated 2026-11-09. Status: Accepted.
- Context: the Issue #1 test-isolation fix (ADR-019) and the Issue #5
  compatibility policy (ADR-020) are not on `origin/main` yet.
- Decision: `feature/2-shared-branding` is stacked on
  `feature/5-ckan-compatibility`, which is stacked on
  `feature/1-test-db-isolation`, which is based on `origin/main` (`bae43e6`,
  Issue #1 merged as PR #7).
- Consequences: merge in the order `feature/1-test-db-isolation` →
  `feature/5-ckan-compatibility` → `feature/2-shared-branding`, or rebase this
  branch onto `main` after the other two have merged.

## ADR-028: Light surfaces aligned with the legacy sites

- Date: 2026-11-03. Status: Accepted. Amends the surface colours chosen for Issue #2.
- Context: the Data, Sample and PIDINST public sites all render a `#f2f2f1`
  masthead, a `#d8d9d7` footer with royal-blue text (`#282572`, 9.28:1), and a white
  homepage search box over a royal-blue keyword strip. The first core theme used a
  white masthead, a royal-blue footer and a royal-blue search box. Only the legacy
  muted footer text (`#7e7caa`, 2.77:1) fails WCAG AA.
- Decision: change tokens only: `--auscope-masthead-bg` to the surface colour,
  `--auscope-footer-bg` / `--auscope-footer-color` to grey / royal blue, and new
  `--auscope-home-search-bg`, `--auscope-home-search-color` and
  `--auscope-home-search-tags-bg` (white, text, royal blue). The footer still takes
  its focus-ring and heading colours from `--auscope-footer-color`, so a consumer
  can restore a dark footer by changing the two footer tokens. The dark-surface rule
  moves from `.homepage .module-search` to the `.tags` strip. No muted footer colour
  is added. The teal line under the masthead stayed temporarily as the brand accent;
  ADR-029 later removed it when Issue #3 aligned the complete header geometry.
- Consequences: one look across all four repositories with no new selectors or
  templates. Footer content and layout, header text, and the homepage layout remain
  Issue #3. CKAN's white "Powered by ckan" footer image is faint on grey until
  Issue #3 replaces the footer. Differences kept on purpose are listed in
  `docs/design-baseline.md`.

---

## Verification record: Issue #2 (2026-11-03)

Environment: Windows host, Python 3.12.5, Podman 6.0.2; `ckan-dev` runs CKAN 2.12.1
on Python 3.14.10 (pytest 9.1.1). Browser: Microsoft Edge (headless, via Playwright
1.64.1 for Python with `channel="msedge"`).

| Check | Result |
|---|---|
| `ruff check .` (ruff 0.17.3) | `All checks passed!` |
| `pytest --ckan-ini=test.ini -p no:cacheprovider -v ckanext/auscope_core` | `56 passed` (7 in `test_plugin.py`, 14 in `test_theme.py`, 35 in `test_theme_css.py`) |
| Contrast test mutation: `--auscope-color-royal-blue: #59c2aa` | 9 failed (8 contrast pairs and the `-rgb` triplet test); reverted |
| Dark-surface test mutation: footer `--bs-heading-color: inherit` | the `.site-footer` dark-surface test failed; reverted |
| Favicon (Pillow 12.3.0 in `ckan-dev`) | `(64, 64) RGBA`; copied logos match the source MD5s |
| `pip wheel --no-deps` (clean `build/`) and listing | contains `webassets.yml`, the 4 CSS files, `js/auscope_core.js`, `templates/base.html`, the 4 PNGs and `ASSETS-LICENSES.md`; no `auscope_core.css` and no `.gitkeep` under `templates/` or `public/` (`i18n/.gitkeep` remains). No font files (excluded, ADR-024) |
| Wheel installed into a clean venv | entry point `ckanext.auscope_core.plugin:AuscopeCorePlugin`; CSS, PNGs, licence file and `templates/base.html` present in site-packages |
| Dev stack pages `/`, `/dataset`, `/dataset/auscope-branding-check`, `/user/login`, `/about` | all 200; all 20 same-origin CSS/JS/image URLs they reference return 200 (`/auscope_core/images/auscope-logo.png` and `auscope-favicon.png` as `image/png`) |
| Rendered `<head>` | `main.css` < `auscope_core-tokens.css` < `auscope_core.css`; logo `src` and favicon `href` point at `/auscope_core/images/` |
| `podman compose logs --since 30m ckan-dev` searched for `unknown asset`, `Traceback`, ` 404 `, ` 500 ` | no asset or page errors. 404s only from the seed script's expected `organization_show` / `package_show` existence checks. One `PermissionError` traceback from the image start script writing `/srv/app/src/ckan/test-core.ini` on container restart; not caused by this extension |
| Headless Edge, 1280×900 and 375×800, home, `/dataset` and the demo dataset (33 checks) | all passed: masthead background equals `--auscope-masthead-bg` (white); logo 48 px / 36 px tall; footer `rgb(40, 37, 114)` with white text; "Search data" and "Popular tags" white; homepage search input and popular-tag focus outlines white, submit button outline royal blue at −3 px offset; Dataset tab focus outline 3 px solid royal blue; 375 px toggler focus outline 3 px solid; notes links underlined; no horizontal overflow added by the theme. 0 console errors, 0 page errors, 0 responses ≥ 400 |
| Screenshots (viewed) | light masthead with teal line and AuScope logo, light grey surface, white readable headings on the blue homepage search box, blue footer with white text, collapsed toggler at 375 px, `/dataset` at 375 px wraps without clipping |
| Reference repositories | ckan-docker HEAD `2c10d5b0`, 8 porcelain entries; PIDINST HEAD `974efdfd`, 4 modified and 6 untracked: identical to the snapshot |

Demo dataset: created in the dev database by a scratch script run inside `ckan-dev`.
It creates a dev-only sysadmin with a random password, gets an API token inside the
container, and calls `organization_create` and `package_create`
(`auscope-branding-check`, notes with a Markdown paragraph link and a list-item
link). The token is never printed or stored in the repository.

Not verified: CKAN 2.11.4 and 2.10.1; browsers other than Edge (Chromium); a manual
keyboard and screen-reader walkthrough by a person; the menu toggler opened and nav
links tapped at 375 px; RTL rendering. CKAN 2.12.1 itself overflows a 375 px
viewport by 6 px (`.row` negative margins in the page and footer); this exists with
the AuScope stylesheets removed and is not changed by this issue.

## Verification record: Issue #2 visual consistency review (2026-11-03)

| Check | Result |
|---|---|
| Live legacy sites (headless Edge, GET only), home, `/dataset/` and one record page at 1280 and 375 px | captured for Data and PIDINST; Sample home and list only (no record link found). Screenshots and computed styles in `.agents/tasks/screenshots/legacy/` (not committed) |
| `ruff check .` (ruff 0.17.3) | `All checks passed!` |
| `pytest --ckan-ini=test.ini -p no:cacheprovider -v ckanext/auscope_core` | `61 passed` |
| Headless Edge, 1280×900 and 375×800, home, `/dataset`, demo dataset, `/user/login` | 58 of 58 checks passed: masthead `rgb(242, 242, 241)`; footer `rgb(216, 217, 215)` with royal-blue text, links and focus ring; white search box with royal-blue heading; royal-blue tags strip with white heading and white tag focus ring; login button royal blue. 0 console errors, 0 page errors, 0 responses ≥ 400 |
| Wheel built and installed into a clean venv | entry point present; 4 CSS files, JS placeholder, `base.html`, 4 PNGs and `ASSETS-LICENSES.md` packaged |
| Reference repositories | HEAD and `git status --porcelain` identical before and after |

Found during the review: running the test suite in `ckan-dev` emptied the
development database (the demo dataset, organisation and user were gone afterwards,
and had to be re-seeded before the browser check). The likely cause is that the
container's `CKAN_SQLALCHEMY_URL` environment variable overrides `sqlalchemy.url`
from `test.ini`. Not changed here; it needs its own fix, in the same way ADR-016
isolated Solr. Fixed by ADR-019 (`docker/ckan/test-env.sh`), which this branch now
contains.

## Verification record: Issue #2 final checks (2026-11-09)

Branch `feature/2-shared-branding`, not rebased onto `feature/1-test-db-isolation`.
Windows host, Python 3.12.5, Podman 6.0.2, CKAN 2.12.1 in `ckan-dev`, Playwright
1.64.1 with headless Edge. Issue #2 acceptance criteria re-read from GitHub on
2026-11-09.

| Check | Result |
|---|---|
| `podman compose up -d`, then `GET /api/3/action/status_show` | `ckan_version` `2.12.1`; extensions `auscope_core`, `image_view`, `text_view`, `datatables_view`, `envvars` |
| `ruff check .` (ruff 0.17.3) | `All checks passed!` |
| `podman compose exec -w /srv/app/src_extensions/ckanext-auscope-core ckan-dev pytest --ckan-ini=test.ini -p no:cacheprovider -v ckanext/auscope_core` | `61 passed in 33.28s`; repeated with `-q`: `61 passed in 27.61s`, exit 0. Run before seeding because on this branch it empties the dev DB |
| `sh .agents/tasks/seed_dataset.sh` in `ckan-dev` (scratch, not committed) | `user created`, `organization created`, `dataset created`, exit 0; the two `curl: (22) ... 404` lines are the expected existence checks |
| `.agents/tasks/browser_check.py`, 1280×900 and 375×800, `/`, `/dataset`, `/dataset/auscope-branding-check`, `/user/login` | 58 of 58 checks passed, `all_ok: True`; 0 console errors, 0 page errors, 0 responses ≥ 400. Theme adds no horizontal overflow (375 px: 381 with and without the theme, the CKAN baseline) |
| `python -m pip wheel --no-deps -w $env:TEMP\acore-wheel-final .` | `ckanext_auscope_core-0.1.0-py3-none-any.whl`, 26 entries, including `webassets.yml`, `base.css`, `branding.css`, `components.css`, `tokens.css`, `js/auscope_core.js`, `templates/base.html`, 4 PNGs under `public/auscope_core/images/` and `ASSETS-LICENSES.md` |
| Reference repositories (`git rev-parse`, `git status --porcelain`) | ckan-docker HEAD `2c10d5b0`, 8 entries; PIDINST HEAD `974efdfd`, 10 entries: unchanged |
| `podman compose down` | containers and network removed; volumes `ckan_storage`, `pg_data`, `solr_data`, `solr_test_data` kept |

Acceptance criteria: branding works in CKAN (browser checks above); shared assets are
packaged (wheel listing); styling is reusable (tokens in `tokens.css`, overrides
documented in `README.md` and `docs/design-baseline.md`, 61 tests).

Not verified: the wheel was not reinstalled into a clean venv in this run (done in
the earlier records); CKAN 2.11.4 and 2.10.1; browsers other than Edge; a manual
keyboard and screen-reader walkthrough. Logo redistribution permission from AuScope
is still an assumption (ADR-024).

## Verification record: rebase onto main (2026-11-09)

Stack: `main` (`bae43e6`) ← `feature/1-test-db-isolation` ←
`feature/5-ckan-compatibility` ← `feature/2-shared-branding`. ADRs renumbered:
the compatibility ADR is ADR-020 and the Issue #2 ADRs are ADR-021 to ADR-028.
Windows host, Python 3.12.5, Podman 6.0.2, CKAN 2.12.1 in `ckan-dev`.

| Check | Result |
|---|---|
| `ruff check .` (ruff 0.17.3) on all three branches | `All checks passed!` |
| `sh docker/ckan/test-env.sh ckan -c test.ini db init` in `ckan-dev` | `Upgrading DB: SUCCESS` on all three branches |
| `sh docker/ckan/test-env.sh pytest --ckan-ini=test.ini -p no:cacheprovider -v ckanext/auscope_core` | `7 passed` on `feature/1-test-db-isolation` and `feature/5-ckan-compatibility`; `61 passed in 39.55s` on this branch |
| Seed the demo dataset, re-run the wrapped pytest, then `GET /dataset/auscope-branding-check` | `61 passed in 49.54s`; the page still returns 200 (dev DB untouched) |
| `podman compose up -d --build`, then `GET /api/3/action/status_show` | `ckan_version` `2.12.1`; extensions `auscope_core`, `image_view`, `text_view`, `datatables_view`, `envvars` |
| `.agents/tasks/browser_check.py` (headless Edge, 1280×900 and 375×800) | 58 of 58 checks passed; 0 console errors, 0 page errors, 0 responses ≥ 400 |
| `python -m pip wheel --no-deps -w $env:TEMP\acore-wheel-rebase .` | `ckanext_auscope_core-0.1.0-py3-none-any.whl`, 26 entries, including the 4 CSS files, `templates/base.html`, 4 PNGs and `ASSETS-LICENSES.md` |
| Reference repositories (`git rev-parse`, `git status --porcelain`) | ckan-docker HEAD `2c10d5b0`, 8 entries; PIDINST HEAD `974efdfd`, 10 entries: unchanged |

Not verified: CI was not re-run; CKAN 2.11.4 and 2.10.1.

## ADR-029: Native CKAN blocks are the shared layout API

- Date: 2026-11-10. Status: Accepted.
- Context: Data, Sample and PIDINST all use an icon/title header, repository-specific
  navigation and a three-column AuScope footer. Their copied templates also replace
  large parts of `page.html`, even though CKAN 2.12.1 already provides the required
  skip link, breadcrumb and responsive primary/secondary grid.
- Decision:
  - use native `ckan.site_title` for the repository name and `ckan.site_logo` for
    the mark; the AuScope default logo changes from the full wordmark to its icon,
    and `.env.example` supplies an explicit development-only site title;
  - keep CKAN's account controls, responsive menu, site search and navigation
    blocks, so consumer extensions override `header_site_navigation_tabs` for
    product routes and `header_account_notlogged` for AAF/contact workflows;
  - override only `footer_content` and expose `auscope_footer_*` blocks for the
    common contact, funding, community and acknowledgement sections;
  - override only the homepage `primary_content` geometry, retaining CKAN's
    `search`, `promoted`, `featured_group` and `featured_organization` blocks; and
  - do not override `page.html`; provide a namespaced `page_section` macro for
    reusable CKAN module markup instead.
- Asset decision: the legacy NCRIS image remains excluded because no redistribution
  permission was found. The footer provides the NCRIS attribution and official
  links as text. A consumer with an approved image can override the focused
  `auscope_footer_funding_branding` block and must add the asset to
  `ASSETS-LICENSES.md`.
- Visual-baseline refinement: use the common legacy contact details, funding text,
  current Bluesky/Instagram/LinkedIn links, complete acknowledgement, 60 px desktop
  mark, 1.2rem navigation and centred mobile brand/toggler geometry. The earlier
  masthead accent line and default CKAN attribution/language controls are omitted
  because they do not appear in the reference sites; their standard block names
  remain available to consumers. Annual reporting links stay repository-owned.
- Consequences: consumers customise shared layouts without copying them, while
  repository routes, homepage copy and workflows remain outside the core. The
  upgrade surface is three focused layout overrides plus `base.html`, rather than a
  copied `page.html`.

## ADR-030: Legacy typography with consumer-supplied Calibre

- Date: 2026-11-10. Status: Accepted.
- Context: the three established sites use `CalibreWeb-Light.woff` for body text and
  `CalibreWeb-Medium.woff` for footer labels, a 1.063rem body, and an explicit
  2rem/1.75rem/1.313rem heading scale. Neither reference repository contains a
  font licence or redistribution grant. Core's system-only 1rem scale made the
  CKAN 2.12 site visibly heavier and more compact.
- Decision:
  - use the established `Calibre-light` and `Calibre-Medium` family names in public
    tokens, followed by Inter/Segoe UI/Roboto/Arial fallbacks;
  - reproduce the established body, heading, control, footer-label and homepage
    card metrics through existing token and CSS layers;
  - ship no font binaries and no `@font-face` URLs; a licensed consumer supplies
    those declarations in its own bundle;
  - initially set the `body` background directly to the footer token so short pages
    remained grey below the footer without changing Bootstrap's `--bs-body-bg`;
    the 2026-11-17 layout review supersedes this masking workaround by making
    CKAN's direct-child page structure a minimum-viewport column flex layout,
    giving the normal-flow footer an automatic block-start margin, and using the
    page-surface token behind genuine spare space. `100vh` is retained as the
    fallback before `100dvh`; CKAN/Bootstrap containers and grids remain the only
    content-width system; and
  - retain Core's focus indicators, underlined prose links, contrast-safe footer
    text, semantic button variants and royal-blue active-nav indicator.
- Consequences: deployments with licensed Calibre files match the established type
  rendering; other deployments keep the same metrics with system fallbacks. The
  shared CSS remains free of font assets, `url()` and new template overrides.

## Verification record: Issue #3 (2026-11-10)

Environment: Windows host, Python 3.12.5, Podman 6.0.2; `ckan-dev` runs CKAN
2.12.1 on Python 3.14.10. Browser: Microsoft Edge through Playwright 1.64.1.

| Check | Result |
|---|---|
| Guarded test DB initialisation | `sh docker/ckan/test-env.sh ckan -c test.ini db init`: `Upgrading DB: SUCCESS` |
| Full guarded suite | `70 passed in 46.87s` after the final typography alignment |
| Development-data isolation | `auscope-branding-check` kept ID `884877d4-2a6a-40aa-bbfc-71d164ac6932` before and after the guarded suite |
| Ruff 0.17.3 in `ckan-dev` | `All checks passed!` |
| Wheel | `ckanext_auscope_core-0.1.0-py3-none-any.whl`, 31 entries; includes all five shared templates and four CSS files |
| HTTP pages and internal navigation destinations | `/`, `/dataset`, `/organization`, `/group`, `/about`, `/user/login` and the demo dataset all returned 200 |
| Edge at 1280×900 and 375×800 | 122 of 122 checks passed across home, dataset list/detail, login and about; exact body and footer-label metrics, grey body/footer background, keyboard-opened mobile menu, focus outlines, full-width search, responsive footer and theme overflow checks passed; 0 console errors, page errors or responses at least 400 |
| Fresh public-site comparison | Read-only GET captures of Data, Sample and PIDINST at both viewports completed; mark/title/nav sizing, borderless masthead, centred mobile brand and three-column/stacked footer now align closely |
| Intentional differences | Calibre family names and metrics are supported but binaries remain consumer-supplied; NCRIS artwork is text-only pending permission; annual reporting links remain consumer content; accessible footer text replaces the legacy 2.77:1 muted colour |
| Reference repositories | Data/Sample HEAD `2c10d5b`; PIDINST HEAD `974efdf`; their pre-existing status entries were unchanged |

The development Compose stack remains running for manual review at
`http://localhost:5000`. Not verified: CKAN 2.11.4 or 2.10.1, browsers other than
Edge, screen-reader output, consumer plugins integrated end to end, or the legacy
Sample record page (no public record link was available). Interactive Windows
browser control timed out awaiting app approval; the headless Edge harness and
captured screenshots completed the browser review instead.

## ADR-031: Opt-in native facet selector; keep CKAN presentation defaults

- Date: 2026-11-10. Status: Accepted.
- Context: the Issue #4 review found that Sample and PIDINST have byte-identical
  multi-select facet templates and JavaScript. Their implementation embeds CSS,
  depends on Select2, initialises a module from an inline script and reloads the
  page after a delay. Other apparent duplicates either copy CKAN templates or
  contain collection, visibility, membership, schema, DOI, taxonomy, lifecycle or
  other repository policy. CKAN 2.12.1 already supplies maintained dataset,
  resource, organisation, group and link-facet snippets, while Bootstrap supplies
  buttons, alerts and badges.
- Decision: add one opt-in `snippets/auscope_core/facet_select.html` component for
  the demonstrated Sample/PIDINST use case. Use a native multiple select in a GET
  form with an explicit label, help text and submit button; preserve repeated query
  values, drop the changed facet and pagination, and require no JavaScript. Keep
  namespaced layout rules in `components.css`. Do not globally override CKAN's
  facet or presentation snippets, copy the legacy JavaScript/vendor assets, or add
  wrappers around Bootstrap components.
- Consequences: Sample and PIDINST can delete a duplicated template and module when
  they adopt Core, while Data and RAiD remain on CKAN's preferable link facets.
  Product schemas and workflows remain outside Core. The control works without
  JavaScript and adds no runtime dependency; a native multiple select is less
  visually rich than Select2 but has a smaller upgrade and accessibility surface.

## Verification record: Issue #4 (2026-11-10)

Environment: Windows host; CKAN 2.12.1 on Python 3.14.10 in the existing
`ckan-dev` container. All pytest and database-capable commands used
`docker/ckan/test-env.sh` and therefore the dedicated `ckan_test`, `solr-test` and
test Redis settings.

| Check | Result |
|---|---|
| Isolated component tests | `3 passed in 4.53s` (final run) |
| Complete guarded suite | `73 passed in 39.42s` |
| Ruff 0.17.3 in `ckan-dev` | `All checks passed!` |
| Wheel build | `ckanext_auscope_core-0.1.0-py3-none-any.whl`, 33 entries; includes `facet_select.html` and the component CSS |
| Accessibility structure | Render test verifies associated label, described help text, native multi-select, selected state, explicit submit button and no inline script/style |
| Responsive contract | Component CSS verifies full inline width, a usable minimum control height and grid layout; no fixed width or breakpoint-specific override |
| Reference repositories | Data/Sample HEAD `2c10d5b` with its existing 8 status entries; PIDINST HEAD `974efdf` with its existing 10 status entries; no files changed by Issue #4 |

Not verified: a live consumer integration (none yet calls the opt-in snippet), a
manual screen-reader walkthrough, or browser rendering at named viewport sizes.
The Windows browser-control host was unavailable, and Playwright is not installed
on the host or in `ckan-dev`. CKAN 2.11.4 and 2.10.1 remain unverified under the
project compatibility policy.

## ADR-032: Optional extension profiles stay outside Core dependencies

- Date: 2026-11-10. Status: Accepted.
- Context: Data, Sample and PIDINST install a similar but inconsistent set of
  Scheming, composite, spatial, DOI, DCAT, contact, storage and authentication
  extensions. Most sources float on branches, while PIDINST alone needs group
  Scheming and taxonomy. Their schemas, validators, credentials and lifecycle
  policies are repository-specific.
- Decision: keep Core's runtime dependency list empty beyond CKAN. Coordinate exact
  third-party releases/commits through capability-based constraints in deployment
  tooling, and record only combinations that pass exact-version integration tests.
  Keep Scheming YAML and domain configuration in consumer extensions. Test Core in
  isolation on CKAN 2.12.1; test optional combinations in consumer/integration
  profiles using isolated database, Solr and Redis services. The full inventory and
  workflow are in `docs/extension-compatibility.md`.
- Consequences: no repository is forced to install unused plugins, and a Core theme
  update cannot silently change a database or publishing extension. Migration work
  must first replace floating sources with reviewed immutable pins. The current
  Data/Sample/PIDINST stacks and CKAN 2.11.4/2.10.1 combinations remain unverified.

## Verification record: Issue #5 inventory and Core compatibility (2026-11-11)

Environment: Windows host with Podman 6.0.2; `ckan-dev` runs CKAN 2.12.1 on
Python 3.14.10. All database-capable commands used `docker/ckan/test-env.sh` and
the dedicated `ckan_test`, `solr-test` and test Redis settings.

| Check | Result |
|---|---|
| Start point | fetched `origin/main` at `f8cff21`; created `feature/5-extension-compatibility` |
| Reference inventory | Data/Sample CKAN 2.10.1 at `2c10d5b`; PIDINST CKAN 2.11.4 at `974efdf`; Dockerfiles, safe config keys/plugin lists, startup scripts, package metadata and Scheming YAML inspected read-only |
| Guarded test DB initialisation | `ckan -c test.ini db init`: `Upgrading DB: SUCCESS`; database remained at CKAN head `9445ce34fc23` |
| Complete guarded suite | `73 passed in 27.87s` on CKAN 2.12.1 |
| Ruff 0.17.3 in `ckan-dev` | `All checks passed!` |
| Wheel from a disposable container copy | `ckanext_auscope_core-0.1.0-py3-none-any.whl`, 82,788 bytes; SHA-256 `26bab7650768ccfa19de45a7b8f2aa2549a8a2f5387eaac8372a0ff2f8dd0703` |
| Reference repositories after analysis | unchanged: Data/Sample `2c10d5b` with 8 pre-existing status entries; PIDINST `974efdf` with 10 pre-existing entries |

The existing GitHub Actions workflow was reviewed and already covers the Issue #5
Core-only requirements: exact CKAN 2.12.1, non-editable installation, template
inheritance/rendering, Webassets registration/order/serving and reusable components.
No CI or test code was added merely to duplicate this coverage. The remote workflow
was not run because this branch was not pushed. Consumer stacks, AuScope extension
forks, CKAN 2.11.4 and CKAN 2.10.1 remain unverified.

## ADR-033: Pure geographic primitives; consumer-owned spatial policy

- Date: 2026-11-17. Status: Accepted.
- Context: Data, Sample and PIDINST contain near-identical latitude, longitude and
  bounding-box helpers. Their larger location validators differ: Sample alone
  validates elevation; Sample and PIDINST convert only the first feature into the
  `spatial` field; requiredness, `noLocation` and EPSG handling are embedded in
  consumer schemas. The copied validators also skip features whose geometry type
  does not match the selected location type.
- Decision: expose dependency-free parsing/validation functions from
  `ckanext.auscope_core.logic.validators`. Reject booleans and non-finite numbers;
  use GeoJSON longitude/latitude ordering; support Point and Polygon objects,
  Features and non-empty FeatureCollections; enforce an explicitly requested
  geometry type across every feature. Require strict west/south/east/north bounding
  box ordering and reject antimeridian crossing rather than wrapping coordinates.
  Do not register a CKAN validator or modify consumer schemas in this stage.
- Consequences: consumers can replace proven duplicate primitives without gaining
  a Shapely, `ckanext-spatial` or CKAN dependency. Direct four-item bounding-box
  sequences are accepted in addition to the legacy string forms, while boolean
  coordinates, unclosed Polygon rings and mismatched geometry types are deliberately
  stricter than the reference implementations. Consumers still own requiredness,
  field clearing, elevation, CRS conversion, feature-cardinality and spatial-index
  policy. Antimeridian support requires a future explicit representation and index
  contract rather than a change to these bounds.

## Verification record: geographic validation primitives (2026-11-17)

Environment: Windows host with Podman 6.0.2; one-off `ckan-dev` containers used
CKAN 2.12.1 on Python 3.14.10. Database-capable commands ran through
`docker/ckan/test-env.sh` with the dedicated `ckan_test`, `solr-test` and test Redis
settings. The persistent `ckan-dev` service was not needed because host port 5000
was already in use.

| Check | Result |
|---|---|
| Pure geographic tests on the host | `73 passed in 0.15s`; host lacked CKAN/SQLAlchemy, producing configuration-filter warnings only |
| Guarded test DB initialisation | Database remained at CKAN head `9445ce34fc23`; `Upgrading DB: SUCCESS` |
| Complete guarded suite | `149 passed in 37.87s` |
| Ruff 0.17.3 in `ckan-dev` | `All checks passed!` |
| Disposable wheel build | `ckanext_auscope_core-0.1.0-py3-none-any.whl`, 91,025 bytes, 38 entries; includes the geographic module and legacy-contract fixture |

No consumer extension or schema was changed. CKAN 2.11.4 and 2.10.1 remain
unverified under the compatibility policy.

## ADR-034: Explicit shared FOR/EPSG adapters and versioned read API

- Date: 2026-11-18. Status: Accepted.
- Context: Data, Sample and PIDINST duplicate bare proxy routes for ARDC's ANZSRC
  2020 FOR service and the EPSG Registry API. They use the same provider response
  fields but embed consumer field names, Select2 pagination and stored label
  snapshots in their JavaScript. The legacy routes have no timeouts, server bounds,
  response validation or safe exception mapping, and all consumers already claim
  the same unnamespaced paths.
- Decision: add two explicit provider clients under
  `services.vocabulary`, sharing only result/error/HTTP validation primitives.
  Normalize entries to `id`, `label`, optional `description` and `vocabulary`;
  preserve FOR notations and EPSG codes as strings; expose bounded `search` and
  exact `lookup` methods. Register versioned read-only routes under
  `/api/auscope-core/v1/vocabularies/` through CKAN's `IBlueprint`, and declare URLs,
  connect/read timeouts and limits through `IConfigDeclaration`. Validate clients
  during construction and validate cross-option CKAN configuration during startup.
  Stream and close provider responses while enforcing a configurable byte limit.
  Treat only an upstream lookup 404 as not found; malformed successful responses
  are provider-response failures. Do not register consumer `/api/proxy` aliases,
  add UI, enforce consumer CRS/hierarchy policy or add a cache/retry framework in
  this stage.
- Consequences: consumers gain one safe provider contract and can migrate
  incrementally without changing stored metadata. FOR is explicitly fixed to the
  ANZSRC 2020 vocabulary until a consumer demonstrates version selection. EPSG
  search returns all non-deprecated CRS types; consumer map filters remain local.
  Calls still depend on provider availability, and per-process/shared caching can
  be added later only with an explicit freshness and failure policy. CKAN 2.11.4
  and 2.10.1 remain unverified.

## Verification record: shared FOR/EPSG vocabulary services (2026-11-18)

Environment: Windows host with Podman 6.0.2; one-off `ckan-dev` containers used
CKAN 2.12.1 on Python 3.14.10. Database-capable commands ran through
`docker/ckan/test-env.sh` with `ckan_test`, `solr-test` and the test Redis settings.
The persistent `ckan-dev` service could not bind host port 5000, so tests used
one-off containers without published ports.

| Check | Result |
|---|---|
| Guarded test DB initialisation | Database remained at CKAN head `9445ce34fc23`; `Upgrading DB: SUCCESS` |
| Focused mocked provider/API and plugin-config tests | `81 passed in 14.14s` |
| Complete guarded suite | `223 passed in 72.42s` |
| Ruff 0.17.3 in `ckan-dev` | `All checks passed!` |
| Disposable wheel build | `ckanext_auscope_core-0.1.0-py3-none-any.whl`, 105,855 bytes; SHA-256 `2ebf65e3db53f44c4a0dc51170cc1a124d61672ebf328582d52d11774018be74` |

All automated provider tests use mocked HTTP calls. Read-only manual probes on
18 November 2026 confirmed the documented ARDC FOR search/resource shapes and
EPSG search/generic CRS lookup shapes, but those live services are not CI
dependencies. No consumer extension, schema, legacy proxy route or reference
repository was changed. CKAN 2.11.4 and 2.10.1 remain unverified.

## ADR-035: Opt-in Select2 vocabulary picker with consumer-owned output mappings

- Date: 2026-11-18. Status: Accepted.
- Context: Data, Sample and PIDINST duplicate Select2 3-style FOR/EPSG widgets.
  They hard-code global field IDs and provider response fields while preserving
  useful storage contracts: comma-separated FOR notations plus JSON label
  snapshots, and one EPSG code plus a `"code - name"` label. Core's v1 search API
  intentionally exposes a bounded first page without pagination metadata.
- Decision: add one namespaced, opt-in CKAN JavaScript module and snippet for FOR
  and EPSG. Reuse CKAN's installed jQuery/Select2 through Webassets; add no runtime
  dependency. Accept consumer field names, endpoint/cardinality/search options and
  normalized `{id, label}` initial values. Keep the main submitted value
  identifier-only and provide a minimal list of hidden-output mappings with
  `id`/`label`/`display`/`selection` sources and `first`/`csv`/`json` formats.
  Debounce search, abort superseded requests, ignore stale responses, deduplicate
  IDs and expose safe state messages in an ARIA live region. Always return
  `more: false`; do not simulate pagination or change the v1 API.
- Consequences: consumers can preserve current stored values and migrate one form
  at a time. They must construct complete initial selections from their stored
  code/label fields and continue to own defaults, requiredness, provider-membership
  validation, allowed FOR levels/CRS types and schema serialization policy. The
  picker depends on CKAN's supported frontend stack and must be integration-tested
  against each claimed CKAN version. CKAN 2.11.4 and 2.10.1 remain unverified.

## Verification record: shared vocabulary picker (2026-11-18)

Environment: Windows host with Node 24.15.0 and Podman 6.0.2; one-off `ckan-dev`
containers used CKAN 2.12.1 on Python 3.14.10. All pytest commands ran through
`docker/ckan/test-env.sh` with the dedicated `ckan_test`, `solr-test` and test
Redis settings.

| Check | Result |
|---|---|
| Dependency-free picker JavaScript tests | `8 passed`; FOR/EPSG mapping, single/multiple serialization, edit values, empty/invalid/error responses, removal, duplicates and stale requests |
| Focused template/Webassets/plugin integration | `29 passed in 37.71s` |
| Complete guarded CKAN 2.12.1 suite | `226 passed in 64.86s` |
| Ruff 0.17.3 in `ckan-dev` | `All checks passed!` |
| `git diff --check` | passed |

No browser-level component route exists in Core because the picker is opt-in and
no consumer was migrated in this change. The repository has no browser test
harness for rendering an arbitrary snippet, so browser automation was not added or
claimed. CKAN template rendering, Webassets registration and the module's request
and state behavior are covered independently. No consumer repository, schema,
stored record, legacy proxy route or v1 API response was changed.


## Shared ROR lookup for participating organisations

ROR v2 joins the versioned read-only vocabulary HTTP API and uses the same
request bounds and result shape. Search returns active organisations, and
exact lookup reports all ROR statuses. The canonical URL and checksum helper
can be used offline by consumers. CKAN 2.12.1 bundles Select2 4, so the picker
uses its select and AJAX interfaces while retaining named hidden inputs for
submission. AuScope Composite row events synchronize and release picker state.
RAiD owns the role and date rules. PIDINST adoption is a separate decision.

The integration used Core base `102a5d90781f55d5fed775eddee26cb8a7e43da7`
plus the uncommitted ROR changes, Composite
`6975c935d0134ca10f05af3fd696f690b045ec0b` and Scheming
`de22cc4ecf091ef50cd473be2b6baa767c7ff2d4`.

On CKAN 2.12.1 and Python 3.14.10, the guarded Core suite passed 243 tests
in 31.03 seconds. The picker passed all 9 Node tests and Ruff reported no
issues. The RAiD integration suite passed 16 Action API and Edge tests,
including an outage and reindexing round trip for the ROR picker.

## Shared dataset form sections

Put field membership, section markup and opt-in styling in Core. Consumers
choose the effective Scheming field list and keep field rendering, form stages
and request handling. Use native disclosure controls so keyboard navigation and
expansion work independently of Bootstrap's collapse implementation. RAiD is
the initial consumer. See the [form groups contract](form-groups.md).


## Shared form page UI

Keep CKAN's surrounding page and form blocks in the consumer and add an
opt-in CSS bundle and macros for the stage strip, form header, navigation and
wrapping action row. Use Core's existing palette and form group styling.
Static stages stay outside the keyboard tab order. Consumers can opt into
native links or submit buttons using their existing routes and values.
RAiD presents a single metadata stage on create and keeps its edit
navigation. See the [form page UI contract](form-page.md).


## Opt-in metadata form density

Keep compact control styles in an opt-in Core bundle, including adapters for
the public Composite form classes. Consumers opt in per form and keep their
field definitions, form actions and grouping configuration. Use Arial as the
default within the compact form and expose the form font token for licensed
consumer overrides.

### Contributor discovery and delegated collection

Contributor discovery uses a provider interface backed by the ORCID Public API.
Use the existing vocabulary picker for explicit result selection and persist only
the identifier submitted through the consumer's named input. Cache public data
and application tokens within each worker. Consumer extensions own contributor
policy, project metadata and standards mappings.

ORCID identity authentication and project participation confirmation require
separate provenance. Confirm delegated collection, downstream disclosure and
the permitted release workflow with ORCID before using this component to
publish delegated contributor associations. ISNI remains an identifier option
in RAiD. Its SRU lookup interface can be evaluated as a separate provider after
access and person-record filtering are verified.

[ISNI database interfaces](https://isni.bowker.com/data-inputs-and-outputs)

Public, verified ORCID email can be read through the contributor provider for
consumers which enforce their own editor authorisation. Choose a verified
public primary address when one is available. Public picker results and
lookup responses exclude addresses. The application owns the privacy policy
and any persisted name corrections or contact information.

### Compact metadata forms and enhanced selects

The compact form uses the local system font stack and shared AuScope tokens for
native controls, Select2 and repeated actions. Compact identifier dropdowns
mount under the form wrapper so their detached results inherit the theme and
can extend beyond individual cards. Repeating-card layout belongs to Composite.

The contributor picker can opt into search and manual entry modes that share
one submitted input. The picker keeps the current identifier while the editor
searches and exposes a cancellable change event for consumers that store
identity-specific metadata. The compact repeating actions support CKAN styles
that set button colours directly as well as styles using Bootstrap variables.
Supplementary field help uses a native disclosure.


### Opt-in partial-date entry

Air Datepicker 3.6.0 provides year, month and day views with a dependency-free
browser bundle. As reviewed on 8 December 2026, the latest npm release and latest
visible commits on the v3 branch were from May 2025. Its release cadence is
infrequent. The upstream browser target is modern browsers with CSS custom
properties. AuScope's popup uses the native Popover API and the input remains
editable in browsers without that API. Bundle the MIT-licensed distribution
locally to avoid introducing a runtime service dependency.

The Core snippet uses a text input as the source of truth. Air Datepicker
renders the calendar without binding to that input. Consumers opt in explicitly
and retain ownership of their validation and storage rules.

[Air Datepicker release](https://github.com/t1m0n/air-datepicker/releases/tag/v3.6.0)
[Air Datepicker commit history](https://github.com/t1m0n/air-datepicker/commits/v3/)
[Air Datepicker browser support](https://air-datepicker.com/)

## Explicit search for geographic locations

Core provides an opt-in OpenStreetMap picker with local syntax validation for
typed object IDs and canonical object URLs. Provider search goes through CKAN and
requires a user action. Search uses CKAN's shared Redis to bound cached responses
and limit request starts across workers. The endpoint is configurable, and the
public Nominatim service requires a separate opt-in. Consumers own their schema,
saved selection fields and export mapping. See the
[geographic location picker guide](geographic-location-picker.md).

## Shared resource PID lookup

Core owns resolver syntax, link validation, public DOI provider clients and
the reusable preview control. Each registry can supply its own endpoint to
enforce form-specific authorization and map provider types into its controlled
vocabulary. The browser applies suggestions only to fields named by the
consumer, after confirmation. The registry continues to own stored row
schemas and validation beyond PID syntax.

On 8 December 2026, 319 Core tests passed on CKAN 2.12.1. On CKAN 2.11.4,
318 Core tests passed, with the subsequent standalone PID widget check
verified in a focused 12-test vocabulary API run. The RAiD consumer was
tested on CKAN 2.12.1.

## Opt-in full-width metadata forms

PIDINST, Data and Sample use template blocks to omit the sidebar and
expand the primary column. Core uses a per-template flag so registries
can adopt this layout for individual forms. Emptying CKAN's secondary
block also activates its native sidebar-free wrapper styling. The
existing primary content block supplies the form and its actions.

## Opt-in Calibre font declarations

Core provides an optional Calibre Webassets bundle for the existing font tokens.
The deployment owns the licensed WOFF files and serves them at the PIDINST URLs
under `/base/fonts/`. Keeping the declarations in a separate bundle lets consumers
enable them through `ckanext.auscope_core.calibre.enabled` once both files are served.

The focused theme and CSS tests passed on CKAN 2.12.1 (75 tests). Ruff passed.

## Desktop footer spacing

Use the wider acknowledgement measure and larger desktop spacing found in
PIDINST while retaining compact spacing on phones. The muted footer text has
its own colour token and contrast test. Consumers can place a funding mark in
the existing funding branding block and use the shared funding logo class for
responsive sizing.

On CKAN 2.12.1, 76 focused theme tests and Ruff passed. Chrome verified the
updated RAiD footer at 1440 px and 390 px.

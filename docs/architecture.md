# Architecture

## Overview

`ckanext-auscope-core` holds frontend pieces and small dependency-free utilities the
AuScope CKAN repositories have in common. Each repository keeps its own extension
for schemas, business logic and repository-specific pages, and enables
`auscope_core` alongside it. The extension is developed primarily for CKAN 2.12.1
while retaining a single codebase for older AuScope CKAN versions where the shared
implementation can be verified.

Consumers: Data Repository, Sample Repository, Instrument Registry (PIDINST),
RAiD Repository.

The reference-repository extension inventory, optional capability profiles and
upgrade-test workflow are in
[extension-compatibility.md](extension-compatibility.md). Core deliberately does
not install or activate those optional extensions.

## Layering

```
repository-specific extension   (e.g. Data, Sample, PIDINST, RAiD themes and schemas)
        │ overrides / extends
        ▼
auscope_core                    (shared templates, snippets, assets, static files)
        │ overrides / extends
        ▼
CKAN 2.12.1 core                (never modified)
```

## CKAN compatibility strategy

| CKAN version | Role | Policy |
|---|---|---|
| 2.12.1 | Primary target | Development baseline and required release check; currently verified by the Issue #1 test record |
| 2.11.4 | Secondary target | Required for PIDINST, but compatibility remains unverified until the full integration suite passes on this exact version |
| 2.10.1 | Legacy target | Evaluate when Data and Sample migrate; do not advertise support before that evaluation passes |

The project maintains one implementation across these versions where practical.
Code uses public CKAN extension APIs shared by the targets. Compatibility wrappers,
conditional imports and version checks are introduced only in response to a proven
incompatibility and must be exercised by version-specific tests. A newer API is not
backported pre-emptively, and the primary target is not constrained merely to retain
an unused legacy pattern.

The package currently requires Python 3.10 or newer. CKAN 2.11.4 supports Python
3.9+, and CKAN 2.10.1 supports Python 3.7+, so deployments of those CKAN versions on
Python 3.9 or older cannot install this package under the current policy. This is an
environment constraint, not evidence that the extension works on the remaining
version combinations.

### Current implementation review

The minimal plugin uses APIs available in all three target versions:

- `SingletonPlugin` with `IConfigurer.update_config`;
- `toolkit.add_template_directory` and `toolkit.add_public_directory`, which populate
  `plugin_template_paths` and `plugin_public_paths`;
- `toolkit.add_resource` and `assets/webassets.yml`; CKAN 2.10.1 requires the `.yml`
  filename, while later versions also accept `.yaml`; and
- `CKANConfig` from `ckan.common` for the method annotation.

No compatibility abstraction is needed in the plugin today. The main future risk is
template drift between CKAN releases: every core template override and block name
must be exercised against each supported version. Webassets bundle registration and
rendered asset URLs must likewise be tested in CKAN, not inferred from YAML parsing.
Tests may inspect `plugin_template_paths`, `plugin_public_paths` and
`computed_template_paths`, which are present in the reviewed versions, but rendered
page and asset-loading tests are the compatibility contract.

## Plugin

`ckanext.auscope_core.plugin:AuscopeCorePlugin`, registered under the
`ckan.plugins` entry point as `auscope_core`.

Interfaces used now:

| Interface | Purpose |
|---|---|
| `IConfigurer.update_config` | `add_template_directory("templates")`, `add_public_directory("public")`, `add_resource("assets", "auscope_core")`; replaces `ckan.site_logo` / `ckan.favicon` with the AuScope files only when they equal CKAN's defaults (ADR-023) |
| `IBlueprint.get_blueprint` | Registers the versioned, read-only FOR/EPSG vocabulary API |
| `IConfigDeclaration.declare_config_options` | Declares provider URLs, timeouts and result bounds under `ckanext.auscope_core.vocabulary.*` |
| `IConfigurable.configure` | Validates cross-option vocabulary bounds and provider URLs during CKAN startup |

Interfaces that may be added later, only for needs shared by all consumers:
`ITemplateHelpers` (shared helpers).

## Reusable UI components

Reusable markup lives under `templates/snippets/auscope_core/` and component CSS
uses the `.auscope-core-*` namespace. Components are opt-in: Core does not override
CKAN's dataset, resource, organisation, group, form or facet snippets globally.
This keeps the default rendering on CKAN's maintained upgrade path and lets a
consumer adopt a component at one explicit call site.

The current components are:

- `page_section.html`, a macro around CKAN's native module classes.
- [form page UI](form-page.md), opt-in presentation for stages, headers, navigation,
  actions and the CKAN form layout. Consumers determine workflow and permissions.
- [form groups](form-groups.md), an opt-in helper and disclosure component for
  dataset forms.
- `facet_select.html`, a native multi-select GET form extracted from the common
  Sample/PIDINST need. It has no JavaScript or third-party dependency and keeps
  repository-specific facet names and item sources in the caller.

Consumer template paths take precedence when their plugin is listed before Core,
so consumers may override a namespaced snippet. Prefer its documented parameters
and consumer CSS first. See `docs/ui-component-analysis.md` for the comparison and
the components deliberately left in CKAN or consumer extensions.

## Plugin order and template resolution

CKAN searches template directories in plugin order: plugins listed earlier in
`ckan.plugins` take priority, and CKAN core templates come last. Consumers should
list their repository-specific plugin before `auscope_core`:

```ini
ckan.plugins = <repository_theme> auscope_core <other plugins> envvars
```

`envvars` stays last, as its documentation requires.

## Template inheritance

- Extend core templates with `{% ckan_extends %}` and override the smallest block
  that does the job. Do not copy whole core templates.
- Put reusable shared snippets under `templates/snippets/auscope_core/` so their
  names cannot clash with core or consumer snippets.
- Keep core template overrides few; each one adds upgrade work.

Current overrides and their deliberately small scope:

| Template | Shared responsibility | Consumer extension points |
|---|---|---|
| `base.html` | Include shared CSS after CKAN's bundle | `auscope_core_styles` |
| `header.html` | Render `ckan.site_logo` beside `ckan.site_title` | AuScope brand blocks and CKAN's account/navigation/search blocks |
| `footer.html` | Established Contact Us, NCRIS funding, community and acknowledgement content | Fine-grained `auscope_footer_*` blocks; CKAN `footer_attribution` / `footer_lang` names remain opt-in |
| `home/index.html` | Full-width search followed by two responsive content columns | CKAN's `search`, `promoted`, `featured_group`, `featured_organization` |

`page.html` is intentionally not overridden. CKAN 2.12.1 already provides the
skip link, breadcrumb, responsive primary/secondary columns and standard page
blocks. Consumers use those blocks directly. The
`snippets/auscope_core/page_section.html` macro provides reusable CKAN `module`,
`module-heading` and `module-content` markup for repository-specific pages.

## Static files and Webassets

- `public/` is served at the site root (registered in CKAN's
  `plugin_public_paths`). Shared files live under `public/auscope_core/`, so they
  are served at `/auscope_core/...` and cannot clash with consumers' `/base/...`
  files (ADR-026).
- `assets/` is the Webassets library `auscope_core`. Bundles defined in
  `assets/webassets.yml` are referenced as `auscope_core/<bundle>`, for example
  `{% asset 'auscope_core/auscope_core-css' %}`.

## Styling architecture

The theme is plain CSS layered over CKAN 2.12.1's unmodified `main.css`
(Bootstrap 5). There is no Sass or Node build step (ADR-021).

| Layer | File | Role |
|---|---|---|
| Design tokens | `assets/css/tokens.css` | `--auscope-*` custom properties on `:root`: palette (with `-rgb` triplets), semantic colours, typography, focus ring, component values. The public customisation API. |
| Bootstrap mapping | `assets/css/base.css` | Assigns tokens to the `--bs-*` variables CKAN reads (`:root, [data-bs-theme=light]`); minimum-viewport flex page shell and normal-flow sticky footer; established AuScope type scale; prose-link underlines; `:focus-visible` outlines; skip link; `prefers-reduced-motion`. |
| Components | `assets/css/components.css` | `--bs-btn-*`, `--bs-nav-pills-*`, `--bs-pagination-*` for primary buttons, pills and pagination; checked and focused form controls. |
| Branding | `assets/css/branding.css` | Targeted rules for CKAN components with hard-coded colours: page surface, masthead, logo size, masthead nav states, toggler, account bar, footer, homepage search. |

Bundles: `auscope_core-tokens` (tokens only) and `auscope_core-css` (base,
components, branding, with `extra.preload: [auscope_core/auscope_core-tokens]`).
CKAN's `include_asset` emits preloaded bundles first and only once.
`auscope_core-js` is registered but not included (ADR-022). The separate
`auscope-core-vocabulary-picker` JavaScript bundle is included only by the opt-in
vocabulary snippet and preloads CKAN's `vendor/jquery`; it does not ship a vendor
library.

Inclusion: `templates/base.html` extends core with `{% ckan_extends %}` and, in
`{% block styles %}`, renders `{{ super() }}` (core `main.css`) followed by the
named block `auscope_core_styles`, which includes `auscope_core-css`. Load order is
therefore core `main.css`, tokens, shared CSS, consumer bundles, then
`ckan.site_custom_css`. Equal-specificity rules in the shared CSS win over core by
order; selectors that compete with more specific CKAN rules state their specificity
in comments.

Rules that keep the theme accessible (ADR-025): brand values only in
`tokens.css`; prose links underlined; focus outlines never removed, with one
`:focus-visible` selector per CKAN `outline: 0` rule on a rendered component;
containers with their own colour scheme (`.site-footer`, the homepage
`.homepage .module-search .tags` strip) set `--auscope-focus-ring-color` and
`--bs-heading-color` to explicit `var(...)` values; teal is decorative only.
`tests/test_theme_css.py` checks token contrast (WCAG AA) and these rules
statically.

The intended look (surfaces, footer, homepage search, typography) and the
deliberate differences from the legacy sites are in
[design-baseline.md](design-baseline.md).

Consumers customise styling by overriding tokens in a later-loaded bundle, by
`ckan.site_custom_css`, by overriding `auscope_core_styles`, or through
`ckan.site_logo` / `ckan.favicon` (README "Theme and branding"). Brand assets and
their licences are listed in `public/auscope_core/ASSETS-LICENSES.md`.
The font tokens prefer `Calibre-light` and `Calibre-Medium`. The shared base
template includes the Calibre Webassets bundle when
`ckanext.auscope_core.calibre.enabled` is true. Consumers supply the licensed WOFF
files under `/base/fonts/`. The font stacks retain their system fallbacks.
CKAN 2.12.1 renders its account bar, header, page content (`.main` on ordinary
pages and `.homepage` around the homepage sections) and footer as direct `body`
children. Core uses that existing structure as a minimum-viewport-height flex
column and gives the direct footer an automatic block-start margin. Spare space
therefore remains page-surface coloured before the footer, while long content keeps
the footer in normal flow. No fixed positioning, page-height calculation or
`page.html` override is needed. CKAN and Bootstrap `.container`/grid rules remain
the single width and responsive-spacing system.

## Configuration

The plugin declares vocabulary provider URLs, connect/read timeouts and result
limits under `ckanext.auscope_core.vocabulary.*` through `IConfigDeclaration`. It
also changes the defaults of `ckan.site_logo` (to the AuScope icon) and
`ckan.favicon` only when CKAN's defaults are still in effect. The shared header
uses CKAN's `ckan.site_title` for the repository name. Navigation and
repository-specific content are template blocks, because their destinations
belong to consumer plugins rather than configuration data. Future AuScope-specific
options must use the `ckanext.auscope_core.` prefix.

## Geographic validation primitives

`ckanext.auscope_core.logic.validators.geographic` is a pure Python layer with no
CKAN or geospatial-library import. It validates finite latitude/longitude values,
GeoJSON positions, ordered bounding boxes and basic Point/Polygon GeoJSON
structures. Raising parsers and boolean convenience wrappers share the same
contract.

The module uses GeoJSON longitude/latitude order. Bounding boxes use
west/south/east/north and require strict west-east and south-north ordering.
Antimeridian-crossing boxes are deliberately rejected rather than wrapped or
split. Polygon rings must be closed, and an expected Point or Polygon type is
enforced across every feature when requested.

This layer does not implement a CKAN validator interface and is not applied by the
Core plugin. Consumers wrap it in their own Scheming/NAVL validators and retain
requiredness, field clearing, elevation, CRS transformation, feature-cardinality
and spatial-index policy. This preserves Core's empty runtime dependency list and
keeps `ckanext-spatial` and Shapely optional.

## Vocabulary services

`ckanext.auscope_core.services.vocabulary` contains two explicit provider clients,
not a generic multi-provider framework. `ForVocabularyClient` adapts ARDC's
versioned ANZSRC 2020 FOR Linked Data API. `EpsgVocabularyClient` adapts the EPSG
Registry CRS API. Both expose `search(query, limit=...)` and `lookup(identifier)`
and return immutable `VocabularyEntry` values with `id`, `label`, optional
`description` and `vocabulary`.

The service layer has no CKAN or consumer-schema import. Provider transport details
and response field names remain inside each adapter. Shared transport code applies
connect/read timeouts, rejects oversized `Content-Length` values, streams at most
the configured byte limit, closes every response, requires a JSON object, and
translates expected failures into typed service exceptions. Provider response
bodies and errors never pass through the public HTTP API.

Client construction validates positive timeouts, positive result/response bounds,
`default_limit <= max_limit`, and non-empty HTTP/HTTPS provider URLs. CKAN runs the
same validation during `IConfigurable.configure`, after declared values are
normalized, so invalid deployment configuration fails during startup rather than
on a browser request.

The view layer in `views/vocabulary.py` reads declared CKAN configuration, creates
the selected client, validates `q` and `limit`, and exposes:

```text
/api/auscope-core/v1/vocabularies/{for|epsg}
/api/auscope-core/v1/vocabularies/{for|epsg}/{identifier}
```

Searches return a bounded first page. Exact FOR or EPSG code queries use the lookup
contract. This is enough for the demonstrated integrations without committing Core
to legacy provider pagination. No cache is present: the reference implementations
had only browser-local Select2 caching, and shared cache freshness/failure policy
has not yet been demonstrated.

The opt-in `snippets/auscope_core/vocabulary_picker.html` component is a CKAN
JavaScript module over the normalized search routes. It accepts vocabulary or
endpoint, cardinality, field name, initial normalized values, placeholder,
minimum query length and result limit. Configured hidden outputs serialize IDs,
labels, readable display values or normalized selections as a first value, CSV or
JSON. Requests are debounced; prior requests are aborted and sequence numbers
prevent stale updates. Select2 provides combobox keyboard/selection behavior and
the snippet adds an ARIA live region for loading, empty and safe failure states.

The main form value remains identifier-only and uses Select2's established single
or comma-separated multiple form shape. Core does not know consumer Scheming field
names or reconstruct label snapshots implicitly. Consumers pass `{id, label}`
initial values from stored fields and retain hierarchy/CRS filtering, requiredness,
defaults, membership validation, legacy proxy aliases and final storage policy.
The search API has no pagination metadata, so the module always reports
`more: false`; a pagination requirement must first define an API contract.

## Out of scope

Business logic, repository-specific schemas (e.g. Scheming YAML), consumer metadata
validation policy, spatial transformation/indexing, harvesters, DOI/IGSN/RAiD
integrations and CKAN core changes.

## Development environment

`docker-compose.yml` runs `ckan-dev` (built from `docker/ckan/Dockerfile.dev`, based
on `ckan/ckan-dev:2.12.1`), `db` (`postgres:15-alpine`), separate `solr` and
`solr-test` services (`ckan/ckan-solr:2.12-solr9`) and `redis` (`redis:7-alpine`).
The extension is installed editable at build time and the repository is bind-mounted
over the same path at `/srv/app/src_extensions/ckanext-auscope-core`.
`docker/postgres/initdb`
creates the CKAN role and the `ckan_default` and `ckan_test` databases. Configuration
comes from `.env` (copied from `.env.example`) through the image's environment
variable support and ckanext-envvars. The example sets `CKAN__SITE_TITLE` to an
explicit development title so the shared icon/title header is visible immediately;
consumer deployments replace it with their repository name.
The database initialisation script passes role names and passwords through psql
variables with identifier/literal quoting. Connection URLs must still percent-encode
reserved characters in passwords.

## Testing

pytest runs inside the `ckan-dev` container with CKAN core's pytest plugin.
`test.ini` inherits CKAN's `test-core.ini` and overrides `solr_url` with the
`solr-test` service. CKAN applies the `CKAN_SQLALCHEMY_URL`, `CKAN_SOLR_URL` and
`CKAN_REDIS_URL` environment variables over both files, and the container sets them
to the development services. Test commands therefore run through
`docker/ckan/test-env.sh`, which swaps in the `TEST_CKAN_*` values (`ckan_test`,
`solr-test`, Redis database 2) and refuses to run if any of them is missing or
equals its development value (ADR-019). Tests check the entry point, plugin
loading, template and public directory registration, the Webassets definitions,
`status_show` and home page rendering (`test_plugin.py`). `test_theme.py` checks
bundle registration, the rendered stylesheet order, that the CSS and images are
served, and the logo and favicon default rule. `test_theme_css.py` is pure Python:
token definitions, contrast pairs, `-rgb` triplets, dark-surface and focus rules,
and licence entries for every image. CI rewrites the hostname to its own test-only
`solr` service. `test_layouts.py` renders the home, dataset list, dataset detail and
login pages; checks the common landmarks and responsive grid; and verifies the
consumer block and macro contracts. CI installs the built package non-editably,
verifies its entry point and packaged runtime directories, runs the installed suite
in `ckan/ckan-dev:2.12.1`, and lints with ruff. Dependency-free Node tests exercise
the vocabulary picker's normalized mapping, output serialization, error states,
request cancellation and out-of-order response protection.

Only CKAN 2.12.1 has been exercised so far. CKAN 2.11.4 and 2.10.1 remain
unverified until their exact-version integration suites or migration evaluations
run successfully; documentation and release metadata must not imply otherwise.
Optional extension combinations are tested in consumer or deployment integration
profiles, not installed in Core's isolated CI image.

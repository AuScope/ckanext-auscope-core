# Geographic location picker

Core provides an opt-in single-location picker for named places and features, including
settlements, administrative areas, islands, mountains, waterways and protected areas.
The place-name input submits a search only with Search or Enter. The separate
**Use an OpenStreetMap link** control validates an object URL or typed path such
as `relation/80500` locally. A saved selection renders from
its supplied label or URI. Users can remove a selection or replace it by
pasting a link while search is unavailable. Direct entry validates identifier
syntax. It does not check that the object currently exists.

## Configuration

Add the following to the CKAN INI **for an approved search endpoint**. Omit the base
URL to disable provider calls. The picker explains the missing configuration and
keeps the direct link control available.

```ini
ckanext.auscope_core.geography.base_url = https://nominatim.example.org
ckanext.auscope_core.geography.user_agent = Your CKAN application (https://catalogue.example.org/contact)
ckanext.auscope_core.geography.allow_public_nominatim = false
ckanext.auscope_core.geography.min_interval_ms = 1000
ckanext.auscope_core.geography.cache_slots = 512
ckanext.auscope_core.geography.cache_ttl_seconds = 900
```

Set the base URL to the service root, including a path prefix if required and omitting
`/search`. Use HTTPS for remote endpoints. HTTP is available for local or internal
deployments. Restart or reload CKAN after changing the configuration. Search requires
a signed-in CKAN user. Core uses the shared Redis instance configured in
`ckan.redis.url`. All workers and replicas of the app must use the same Redis database.
The rate interval limits upstream request starts across the app. The cache has a fixed
number of slots, so colliding queries replace the previous entry. Cache keys include
endpoint, search term, language and limit. Redis is required for upstream admission.
The HTTP client reuses the vocabulary connect, read and response size limits.

Before opting in to the public service, the application developer must approve the
policy and take responsibility for compliance. Public use is for moderate,
user-triggered search, with at most one request per second across the application,
an identifying User-Agent, visible attribution, caching where possible, and a
switchable endpoint. Keep confidential queries away from the public service.
A managed or self-hosted Nominatim service is the production option. The public service
requires an explicit true value for `allow_public_nominatim` as well as an HTTPS
base URL and an interval of at least 1000 ms. [Public Nominatim usage policy](https://operations.osmfoundation.org/policies/nominatim/) · [OpenStreetMap licence and attribution](https://www.openstreetmap.org/copyright)

The same-origin route is `GET /api/auscope-core/v1/geography/search?q=Perth`.
It accepts optional `language` and `limit` (default 10, maximum 40) and returns
`{"items": [...]}`. Each result contains `id`, `schema_uri`, `label`, `type`,
`region` and `country`. Region and country can be empty if the provider has no
matching address details. The type uses provider-style tokens, such as `city` and
`administrative_region`. The picker displays them with spaces.

## Embed and test locally

```jinja
{% snippet 'snippets/auscope_core/geographic_location_picker.html',
    name=name,
    label=_('Location'),
    selection={'id': value, 'label': saved_label},
    output_fields={'label': label_field, 'schema_uri': schema_field},
    errors=errors %}
```

Pass the full indexed input name from Composite and include the row placeholder
in all related field names. The widget submits its identifier in `name`. Add permitted
sibling fields through `output_fields` for the result properties your schema stores.
A selection change emits a bubbling `change` event on the identifier input.
The selected location opens its canonical OpenStreetMap link in a new tab. Forms
with their own card removal and attribution can set `show_remove=false` and
`show_attribution=false`. Render `snippets/auscope_core/openstreetmap_attribution.html`
once for the group. Consumers storing comma-joined label snapshots can use
`saved_label_has_context=true` to distinguish the name and context on reopening.
Consumer schemas should use `normalize_osm_id` from
`ckanext.auscope_core.services.vocabulary.nominatim` in their server-side validation.

Run the Python tests in Core's isolated CKAN test environment after initialising its
test database. They use mocked provider responses and shared-cache clients.

```sh
docker compose exec -w /srv/app/src_extensions/ckanext-auscope-core ckan-dev \
  sh docker/ckan/test-env.sh pytest --ckan-ini=test.ini \
  ckanext/auscope_core/tests/services/test_nominatim.py \
  ckanext/auscope_core/tests/test_geography_api.py \
  ckanext/auscope_core/tests/test_ror.py \
  ckanext/auscope_core/tests/test_orcid.py \
  ckanext/auscope_core/tests/test_vocabulary_api.py

node --test ckanext/auscope_core/tests/js/*.test.js
```

For a local browser check, embed the snippet in a development form with a saved OSM
selection. Open the Network panel, reload, choose Change, and type a query.
These actions should generate no geographic lookup. With an approved or mocked
endpoint configured, click Search or press Enter and check for one request.
Select and remove a result, then test a pasted link with search disabled.

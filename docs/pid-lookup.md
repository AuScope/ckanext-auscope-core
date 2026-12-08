# Persistent identifier lookup

`services.identifiers.normalize_pid(value, scheme=None)` returns the canonical
HTTPS identifier and resolver URI, or `None`. `pid_key` provides a comparison
key for an already validated identifier. `services.urls.website_url` validates
an HTTP(S) link and returns the submitted spelling with surrounding
whitespace removed.

`services.doi.doi_lookup` is the worker-wide DataCite/Crossref client. It returns
a title, provider name and provider resource type. Requests use fixed HTTPS
hosts, reject redirects, and share the bounded vocabulary response reader.
Neither PID syntax checking nor saving a form contacts a provider.

Render `snippets/auscope_core/pid_lookup.html` with `id`, `name` and `value`,
and a label associated with `id`. It loads its own opt-in assets. Optionally pass:

- `required`, `describedby`, `placeholder` and a validated initial `link`.
- `scheme_name` and `scheme_value` for the built-in selector, or `scheme_container`
  for a container that holds the consumer's existing select.
- `targets` with the IDs of the title input and resource-type select. Confirming
  applies a title to the supplied input and a type only when the endpoint's
  `type` value matches a select option.
- `endpoint`, `lookup_context` and `form_params` for a registry-specific GET
  endpoint and context parameters. The default endpoint requires a signed-in
  user and returns `{"suggestion": {"title": suppliedTitle, "provider":
  providerName, "resource_type": providerType}}` or a null suggestion.
- `external_validation=true` when the consumer owns the inline client error.
  The component emits `auscope-pid:change` after adjusting an identifier.

The component does not own controlled types, metadata persistence or registry
permissions. Consumers enforce those rules on the server. The RAiD registry
keeps its existing editor authorization and maps provider types before
responding to its existing DOI endpoint.


(function (root) {
  'use strict';

  const schemaUri = 'https://www.openstreetmap.org/';
  const identifierPattern = /^(?:(?:https?:\/\/)?(?:www\.)?openstreetmap\.org\/)?(node|way|relation)\/([1-9][0-9]{0,18})\/?$/i;

  function normalizeId(value) {
    const match = identifierPattern.exec(value.trim());
    return match ? schemaUri + match[1].toLowerCase() + '/' + match[2] : '';
  }

  function contextParts(item) {
    return [...new Set([(item.type || '').replace(/_/g, ' '), item.region, item.country])]
      .filter((part) => part && part !== item.label);
  }

  class LocationPicker {
    constructor(element, fetcher) {
      this.element = element;
      this.fetcher = fetcher;
      const find = (name) => element.querySelector('[data-location-' + name + ']');
      this.value = find('value');
      this.query = find('query');
      this.uri = find('uri');
      this.linkDetails = find('link-details');
      this.object = find('object');
      this.name = find('name');
      this.context = find('context');
      this.selection = find('selection');
      this.editor = find('editor');
      this.results = find('results');
      this.cancel = find('cancel');
      this.change = find('change');
      this.status = find('status');
      this.outputs = Array.from(element.querySelectorAll('[data-location-output]'));
      this.events = new AbortController();
      const on = (target, name, callback) => {
        if (target) target.addEventListener(name, callback, { signal: this.events.signal });
      };
      on(find('search'), 'click', () => this.submit());
      on(find('link'), 'click', () => this.useLink());
      on(this.cancel, 'click', () => this.reset(true));
      on(find('remove'), 'click', () => this.select(null));
      on(this.change, 'click', () => this.edit(true));
      const onInput = () => {
        this.clearResults();
        this.updateValidity();
      };
      on(this.query, 'input', onInput);
      on(this.uri, 'input', onInput);
      on(this.query, 'invalid', () => {
        if (this.query.validationMessage) this.status.textContent = this.query.validationMessage;
      });
      const onEnter = (action) => (event) => {
        if (event.key !== 'Enter' || event.isComposing || event.keyCode === 229) return;
        event.preventDefault();
        action();
      };
      on(this.query, 'keydown', onEnter(() => this.submit()));
      on(this.uri, 'keydown', onEnter(() => this.useLink()));
      on(this.results, 'click', (event) => {
        const button = event.target.closest('[data-location-choice]');
        if (button) this.select(this.items[Number(button.dataset.locationChoice)]);
      });
      this.reset();
    }

    destroy() {
      this.clearResults();
      this.events.abort();
    }

    clearResults() {
      if (this.pending) this.pending.abort();
      this.pending = null;
      this.items = [];
      this.results.replaceChildren();
      this.results.hidden = true;
      this.status.textContent = this.element.dataset.searchEndpoint ? '' : this.element.dataset.unconfigured;
    }

    edit(moveFocus) {
      this.editor.hidden = false;
      this.cancel.hidden = !this.value.value;
      if (moveFocus) this.query.focus();
    }

    reset(moveFocus = false) {
      this.clearResults();
      this.query.value = '';
      this.uri.value = '';
      this.linkDetails.open = false;
      const id = this.value.value;
      const item = { id };
      this.outputs.forEach((output) => {
        const key = output.dataset.locationOutput;
        if (key === 'schema_uri' && normalizeId(id)) output.value = schemaUri;
        item[key] = output.value;
      });
      const url = normalizeId(id);
      let name = item.label || id;
      const context = contextParts(item);
      if (!context.length && this.element.dataset.savedLabelHasContext !== undefined) {
        const separator = name.indexOf(', ');
        if (separator !== -1) {
          context.push(name.slice(separator + 2));
          name = name.slice(0, separator);
        }
      }
      this.name.textContent = name;
      this.context.textContent = context.join(' · ');
      this.context.hidden = !context.length;
      if (url) this.object.setAttribute('href', url);
      else this.object.removeAttribute('href');
      this.selection.hidden = !id;
      this.editor.hidden = Boolean(id);
      this.cancel.hidden = true;
      this.updateValidity();
      if (moveFocus) (id ? this.change : this.query).focus();
    }

    updateValidity() {
      const required = this.query.getAttribute('aria-required') === 'true';
      const pending = Boolean(this.query.value.trim() || this.uri.value.trim());
      this.query.setCustomValidity(pending || (required && !this.value.value) ? this.element.dataset.required : '');
    }

    select(item) {
      const id = item ? normalizeId(item.id || '') : '';
      this.value.value = id;
      this.outputs.forEach((output) => {
        const key = output.dataset.locationOutput;
        output.value = id ? (key === 'schema_uri' ? schemaUri : item[key] || '') : '';
      });
      this.reset(true);
      const EventType = this.element.ownerDocument.defaultView.Event;
      this.value.dispatchEvent(new EventType('change', { bubbles: true }));
    }

    useLink() {
      this.clearResults();
      const id = normalizeId(this.uri.value);
      if (id) {
        this.select({ id });
      } else {
        this.status.textContent = this.element.dataset.invalidLink;
        this.updateValidity();
      }
    }

    submit() {
      this.clearResults();
      const query = this.query.value.trim();
      const endpoint = this.element.dataset.searchEndpoint;
      if (!endpoint) {
        this.status.textContent = this.element.dataset.unconfigured;
      } else if (!query || query.length > 100) {
        this.status.textContent = this.element.dataset.invalidQuery;
      } else {
        return this.search(endpoint, query);
      }
    }

    async search(endpoint, query) {
      const request = new AbortController();
      this.pending = request;
      this.status.textContent = this.element.dataset.loading;
      const params = new URLSearchParams({ q: query });
      const language = this.element.ownerDocument.documentElement.lang;
      if (language) params.set('language', language.replace(/_/g, '-'));
      try {
        const response = await this.fetcher(endpoint + '?' + params, {
          credentials: 'same-origin', signal: request.signal,
          headers: { Accept: 'application/json' }
        });
        if (this.pending !== request) return;
        if (!response.ok) {
          const message = { 429: 'busy', 504: 'timeout' }[response.status] || 'unavailable';
          this.status.textContent = this.element.dataset[message];
          return;
        }
        const payload = await response.json();
        if (this.pending !== request) return;
        const items = payload.items.filter((item) => item && typeof item.id === 'string'
          && normalizeId(item.id) === item.id && item.id);
        this.renderResults(items);
      } catch (error) {
        if (this.pending === request) this.status.textContent = this.element.dataset.unavailable;
      } finally {
        if (this.pending === request) this.pending = null;
      }
    }

    renderResults(items) {
      this.items = items;
      const document = this.element.ownerDocument;
      items.forEach((item, index) => {
        const row = document.createElement('li');
        row.className = 'list-group-item p-0';
        const button = document.createElement('button');
        button.type = 'button';
        button.className = 'btn btn-link btn-sm text-start w-100';
        button.dataset.locationChoice = index;
        const details = contextParts(item);
        button.setAttribute('aria-label', [item.label || item.id, ...details].join(' · '));
        const name = document.createElement('strong');
        name.className = 'd-block';
        name.textContent = item.label || item.id;
        button.append(name);
        const context = document.createElement('span');
        context.className = 'd-block small';
        context.textContent = details.join(' · ');
        button.append(context);
        row.append(button);
        this.results.append(row);
      });
      this.results.hidden = !items.length;
      this.status.textContent = this.element.dataset[items.length ? 'ready' : 'empty'];
    }
  }

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = { LocationPicker, normalizeId };
  }
  if (root.ckan) {
    root.ckan.module('auscope-core-geographic-location-picker', () => ({
      initialize() {
        this.picker = new LocationPicker(this.el[0], root.fetch.bind(root));
        this.composite = this.el.closest('[data-module~="auscope-composite"]');
        this.onRowCleared = (_event, detail) => {
          if (detail.row[0].contains(this.el[0])) this.picker.reset(true);
        };
        this.onRowRemoved = (_event, detail) => {
          if (detail.row[0].contains(this.el[0])) this.teardown();
        };
        this.composite.on('auscope-composite:row-cleared', this.onRowCleared);
        this.composite.on('auscope-composite:row-removed', this.onRowRemoved);
      },
      teardown() {
        this.composite.off('auscope-composite:row-cleared', this.onRowCleared);
        this.composite.off('auscope-composite:row-removed', this.onRowRemoved);
        this.picker.destroy();
      }
    }));
  }
}(typeof window !== 'undefined' ? window : globalThis));

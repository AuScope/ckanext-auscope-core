/* global ckan */
(function () {
  'use strict';

  const labels = {
    'https://doi.org/': 'DOI',
    'https://hdl.handle.net/': 'Handle',
    'https://scicrunch.org/resolver/': 'RRID',
    'https://web.archive.org/': 'Web Archive'
  };

  ckan.module('auscope-core-pid-lookup', function () {
    return {
      initialize: function () {
        this.root = this.el[0];
        this.messages = this.root.dataset;
        this.field = this.find('value');
        this.toggle = this.find('scheme-toggle');
        this.schemeBox = this.target(this.toggle);
        this.scheme = this.schemeBox?.querySelector('select');
        this.applyButton = this.find('apply');
        this.lookupButton = this.find('doi');
        const detected = ckan.auscopePid.resource(this.field.value.trim());
        this.autoScheme = !this.scheme?.value || detected?.scheme === this.scheme.value;
        this.onEdit = (event) => this.edited(event);
        this.onClick = (event) => this.clicked(event);
        this.field.addEventListener('input', this.onEdit);
        this.field.addEventListener('change', this.onEdit);
        this.scheme?.addEventListener('change', this.onEdit);
        this.root.addEventListener('click', this.onClick);
        this.refresh(false);
      },

      teardown: function () {
        this.pending = null;
        this.field.removeEventListener('input', this.onEdit);
        this.field.removeEventListener('change', this.onEdit);
        this.scheme?.removeEventListener('change', this.onEdit);
        this.root.removeEventListener('click', this.onClick);
      },

      find: function (name) {
        return this.root.querySelector('[data-pid-' + name + ']');
      },

      target: function (element) {
        const id = element.getAttribute('aria-controls');
        return id ? document.getElementById(id) : null;
      },

      parsed: function () {
        return ckan.auscopePid.resource(this.field.value.trim(), this.scheme?.value);
      },

      edited: function (event) {
        if (event.target === this.scheme) {
          this.autoScheme = !this.scheme.value;
          this.schemeOpen = true;
        }
        if (this.scheme && this.autoScheme) {
          const detected = ckan.auscopePid.resource(this.field.value.trim());
          this.scheme.value = detected?.scheme || '';
        }
        if (event.target === this.field && event.type === 'change') {
          const parsed = this.parsed();
          if (parsed) this.field.value = parsed.href;
        }
        this.pending = null;
        this.suggestion = null;
        this.showState('', '');
        this.refresh(true);
        this.root.dispatchEvent(new CustomEvent('auscope-pid:change', {bubbles: true}));
      },

      refresh: function (validate) {
        const parsed = this.parsed();
        const value = this.field.value.trim();
        const badge = this.find('scheme-badge');
        const schemeLabel = parsed && (
          Array.from(this.scheme?.options || []).find((option) => option.value === parsed.scheme)
            ?.textContent.trim() || labels[parsed.scheme]
        );
        badge.hidden = !schemeLabel;
        if (schemeLabel) {
          const message = this.autoScheme ? this.messages.detectedScheme : this.messages.selectedScheme;
          badge.textContent = message.replace('{scheme}', schemeLabel);
        }
        if (this.scheme) {
          const needsSelection = Boolean(value && !parsed);
          const expanded = Boolean(this.schemeOpen || needsSelection);
          this.schemeBox.hidden = !expanded;
          this.toggle.hidden = needsSelection;
          this.toggle.setAttribute('aria-expanded', String(expanded));
          this.toggle.textContent = expanded ? this.messages.hideScheme :
            schemeLabel ? this.messages.changeScheme : this.messages.chooseScheme;
        }
        this.lookupButton.hidden = parsed?.scheme !== ckan.auscopePid.doi;
        const link = this.find('external');
        link.hidden = !parsed;
        if (parsed) link.href = parsed.href;
        else link.removeAttribute('href');
        if (validate && this.messages.pidExternalValidation !== 'true') {
          const invalid = Boolean(value && !parsed);
          this.field.setCustomValidity(invalid ? this.messages.invalid : '');
          if (invalid) this.field.setAttribute('aria-invalid', 'true');
          else this.field.removeAttribute('aria-invalid');
        }
      },

      clicked: function (event) {
        const button = event.target.closest('button');
        if (button === this.lookupButton) this.lookup();
        if (button === this.toggle && this.scheme) {
          this.schemeOpen = !this.schemeOpen;
          this.refresh(false);
          if (this.schemeOpen) this.scheme.focus();
        }
        if (button === this.applyButton && this.suggestion) {
          const {title, type, titleField, typeField} = this.suggestion;
          if (title && titleField) this.applyValue(titleField, title);
          if (type && typeField) this.applyValue(typeField, type.value);
          this.suggestion = null;
          this.showState('success', this.messages.applied);
          this.lookupButton.focus();
        }
        if (button === this.find('dismiss')) {
          this.suggestion = null;
          this.showState('announcement', this.messages.dismissed);
          this.lookupButton.focus();
        }
      },

      applyValue: function (field, value) {
        field.value = value;
        field.dispatchEvent(new Event('change', {bubbles: true}));
      },

      showState: function (state, message) {
        const status = this.find('doi-status');
        status.dataset.state = state;
        status.classList.toggle('visually-hidden', ['announcement', 'result', ''].includes(state));
        this.find('doi-message').textContent = message;
        this.find('doi-loading').hidden = state !== 'loading';
        this.find('doi-success').hidden = state !== 'success';
        this.find('doi-result').hidden = state !== 'result';
        this.lookupButton.setAttribute('aria-disabled', String(state === 'loading'));
      },

      lookup: async function () {
        if (this.pending) return;
        const parsed = this.parsed();
        if (parsed?.scheme !== ckan.auscopePid.doi) return;
        const request = {};
        this.pending = request;
        this.suggestion = null;
        this.showState('loading', this.messages.looking);
        try {
          const url = new URL(this.messages.pidEndpoint, window.location.origin);
          const params = JSON.parse(this.messages.pidContext);
          const form = this.field.form;
          for (const name of this.messages.pidFormParams.split(' ').filter(Boolean)) {
            params[name] = form?.elements.namedItem(name)?.value || '';
          }
          Object.entries(params).forEach(([key, value]) => url.searchParams.set(key, value));
          url.searchParams.set('id', parsed.href);
          const response = await fetch(url, {headers: {'Accept': 'application/json'}});
          if (!response.ok) throw new Error(String(response.status));
          const payload = await response.json();
          if (this.pending !== request) return;
          this.showSuggestion(payload.suggestion);
        } catch (error) {
          if (this.pending === request) {
            this.showState('error', error.message === '429' ? this.messages.busy : this.messages.lookupFailed);
          }
        } finally {
          if (this.pending === request) this.pending = null;
        }
      },

      showSuggestion: function (suggestion) {
        const fields = (this.applyButton.getAttribute('aria-controls') || '').split(/\s+/)
          .map((id) => document.getElementById(id));
        const titleField = fields.find((field) => field?.matches('input, textarea'));
        const typeField = fields.find((field) => field?.matches('select'));
        const type = Array.from(typeField?.options || []).find((option) => option.value && option.value === suggestion?.type);
        const typeLabel = type?.textContent || suggestion?.resource_type;
        if (!suggestion || (!suggestion.title && !typeLabel)) {
          this.showState('empty', this.messages.noMetadata);
          return;
        }
        this.suggestion = {title: suggestion.title, type, titleField, typeField};
        this.applyButton.hidden = !(suggestion.title && titleField) && !type;
        this.find('doi-source').textContent = suggestion.provider;
        this.showValue('title', suggestion.title);
        this.showValue('type', typeLabel);
        this.showState('result', this.messages.lookupReady);
      },

      showValue: function (name, value) {
        const result = this.find('doi-' + name);
        result.hidden = !value;
        result.querySelector('dd').textContent = value || '';
      }
    };
  });
}());


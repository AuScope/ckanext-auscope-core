this.ckan.module('auscope-core-contributor-picker', function ($) {
  'use strict';

  function isOrcid(pid) {
    return /^(?:(?:https?:\/\/)?(?:sandbox\.)?orcid\.org\/)?[0-9]{4}-?[0-9]{4}-?[0-9]{4}-?[0-9]{3}[0-9x]\/?$/i.test(pid.trim());
  }

  return {
    options: {endpoint: ''},

    initialize: function () {
      this.input = this.el.find('[data-contributor-input]');
      this.selection = this.el.find('[data-vocabulary-input]');
      this.nameOutput = this.el.find('[data-contributor-name]');
      this.modes = this.el.find('[data-contributor-modes]');
      this.committed = this.input.val() || '';
      if (this.modes.length) this._initializeModes();
      this.input.on('input.auscopeContributor', this._onInput.bind(this));
      this.input.on('change.auscopeContributor', this._manualChange.bind(this));
      this.selection.on('change.auscopeContributor', this._select.bind(this));
      this.composite = this.el.closest('[data-module~="auscope-composite"]');
      this.onRemoved = function (_event, detail) {
        if (detail.row[0] === this.el.closest('[data-composite-row]')[0]) {
          this.teardown();
        }
      }.bind(this);
      this.composite.on('auscope-composite:row-removed', this.onRemoved);
      this._resolve();
    },

    _initializeModes: function () {
      this.el.on('click.auscopeContributor', '[data-contributor-mode], [data-contributor-change]', (event) => {
        var button = $(event.currentTarget);
        var mode = button.attr('data-contributor-mode') || 'search';
        this._setMode(mode);
        if (mode === 'manual') {
          this.input.trigger('focus');
        } else {
          this.el.find('[data-contributor-search] .select2-selection').trigger('focus');
        }
      });
      this.input.on('invalid.auscopeContributor', () => this._setMode('manual'));
      this.form = this.input[0].form;
      this.onSubmit = this._commitOnSubmit.bind(this);
      if (this.form) this.form.addEventListener('submit', this.onSubmit, true);
      if (this.input.attr('aria-invalid') || (this.committed && !isOrcid(this.committed))) {
        this._setMode('manual');
      } else if (this.committed) {
        this._showProfile({id: this.committed, label: this.el.find('[data-contributor-summary]').attr('data-initial-name')});
      } else {
        this._setMode('search');
      }
    },

    _setMode: function (mode) {
      this.mode = mode;
      this.modes.prop('hidden', mode === 'summary');
      this.modes.find('[data-contributor-mode]').each(function () {
        this.setAttribute('aria-pressed', String(this.dataset.contributorMode === mode));
      });
      this.el.find('[data-contributor-manual]').prop('hidden', mode !== 'manual');
      this.el.find('[data-contributor-search]').prop('hidden', mode !== 'search');
      this.el.find('[data-contributor-summary]').prop('hidden', mode !== 'summary');
      this.el.find('[data-contributor-current]').prop('hidden', !this.committed);
      this.el.find('[data-contributor-current-id]').text(this.committed);
    },

    _showProfile: function (profile) {
      var label = profile.label === profile.id ? '' : profile.label || '';
      this.el.find('[data-contributor-profile-name]').text(label);
      this.el.find('[data-contributor-profile-id]').text(profile.id);
      this.el.find('[data-contributor-affiliation]').text(profile.description || '');
      this._setMode('summary');
    },

    _acceptIdentifier: function (pid) {
      if (pid === this.committed) return true;
      var event = $.Event('auscope:contributor-before-change');
      this.el.trigger(event, [pid]);
      if (event.isDefaultPrevented()) return false;
      this.committed = pid;
      return true;
    },

    _manualChange: function (event) {
      if (this.modes.length && !this._acceptIdentifier(this.input.val())) {
        this.input.val(this.committed);
        event.stopImmediatePropagation();
      }
      this._resolve();
    },

    _commitOnSubmit: function (event) {
      var pid = this.input.val();
      if (pid === this.committed) return;
      this.input.trigger('change');
      if (pid !== this.committed) {
        event.preventDefault();
        // CKAN disables Save in its submit handler. Keep it enabled when the editor cancels.
        event.stopImmediatePropagation();
        this._setMode('manual');
        this.input.trigger('focus');
      }
    },

    _onInput: function () {
      this._abort();
      this._showName('');
      if (this.selection.val()) {
        this.selection.siblings('select').val(null).trigger('change');
      }
    },

    _select: function () {
      var pid = this.selection.val();
      if (pid && this.modes.length) {
        var profile = JSON.parse(this.el.find('[data-vocabulary-output]').val() || '[]')[0];
        if (!profile) return;
        this.selection.siblings('select').val(null).trigger('change');
        if (!this._acceptIdentifier(pid)) {
          this.el.find('[data-contributor-search] .select2-selection').trigger('focus');
          return;
        }
        this._abort();
        this.input.val(pid);
        this._showProfile(profile);
        var name = profile.label === pid ? '' : profile.label;
        this._showName(name);
        this.el.trigger('auscope:contributor-selected', [{id: pid, name: name}]);
        this.el.find('[data-contributor-change]').trigger('focus');
      } else if (pid) {
        this._abort();
        this.input.val(pid);
        var name = this.el.find('[data-vocabulary-output]').val() || '';
        this._showName(name);
        this.el.trigger('auscope:contributor-selected', [{id: pid, name: name}]);
      }
    },

    _resolve: function () {
      this._abort();
      var pid = (this.input.val() || this.el.attr('data-contributor-pid') || '').trim();
      if (!isOrcid(pid)) {
        return;
      }
      this.pending = $.getJSON(this.options.endpoint, {id: pid}).done(function (response) {
        var profile = response.item;
        this._showName(profile && profile.label || '');
        if (profile && this.mode === 'summary') {
          if (!profile.label || profile.label === profile.id) {
            profile.label = this.el.find('[data-contributor-profile-name]').text();
          }
          this._showProfile(profile);
        }
      }.bind(this));
    },

    _showName: function (name) {
      this.nameOutput.text(name).prop('hidden', !name);
      this.el.trigger('auscope:contributor-name', [name]);
    },

    _abort: function () {
      if (this.pending) {
        this.pending.abort();
        this.pending = null;
      }
    },

    teardown: function () {
      this._abort();
      if (this.form) this.form.removeEventListener('submit', this.onSubmit, true);
      this.el.off('.auscopeContributor');
      this.input.off('.auscopeContributor');
      this.selection.off('.auscopeContributor');
      this.composite.off('auscope-composite:row-removed', this.onRemoved);
    }
  };
});

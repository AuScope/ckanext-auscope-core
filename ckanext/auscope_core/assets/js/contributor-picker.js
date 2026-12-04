this.ckan.module('auscope-core-contributor-picker', function ($) {
  'use strict';

  return {
    options: {endpoint: ''},

    initialize: function () {
      this.input = this.el.find('[data-contributor-input]');
      this.selection = this.el.find('[data-vocabulary-input]');
      this.nameOutput = this.el.find('[data-contributor-name]');
      this.input.on('input.auscopeContributor', this._onInput.bind(this));
      this.input.on('change.auscopeContributor', this._resolve.bind(this));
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

    _onInput: function () {
      this._abort();
      this._showName('');
      if (this.selection.val()) {
        this.selection.siblings('select').val(null).trigger('change');
      }
    },

    _select: function () {
      var pid = this.selection.val();
      if (pid) {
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
      if (!/^(?:(?:https?:\/\/)?(?:sandbox\.)?orcid\.org\/)?[0-9]{4}-?[0-9]{4}-?[0-9]{4}-?[0-9]{3}[0-9x]\/?$/i.test(pid)) {
        return;
      }
      this.pending = $.getJSON(this.options.endpoint, {id: pid}).done(function (response) {
        this._showName(response.item && response.item.label || '');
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
      this.input.off('.auscopeContributor');
      this.selection.off('.auscopeContributor');
      this.composite.off('auscope-composite:row-removed', this.onRemoved);
    }
  };
});

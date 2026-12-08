'use strict';

const assert = require('node:assert/strict');
const test = require('node:test');
const { LocationPicker, normalizeId } = require('../../assets/js/geographic-location-picker.js');

class Control extends EventTarget {
  constructor() {
    super();
    this.dataset = {};
    this.children = [];
    this.value = '';
  }

  getAttribute() { return null; }
  setAttribute(name, value) { this[name] = value; }
  removeAttribute(name) { delete this[name]; }
  focus() { this.focused = true; }
  setCustomValidity(message) { this.validationMessage = message; }
  replaceChildren() { this.children = []; }
  append(child) { this.children.push(child); }
  click() { this.dispatchEvent(new Event('click')); }
}

function harness({ saved = '', savedLabel = 'Saved place', savedLabelHasContext, fetcher, endpoint = '/geography/search' } = {}) {
  const controls = {};
  for (const key of ['value', 'query', 'uri', 'link-details', 'object', 'name', 'context', 'selection', 'editor', 'results',
    'cancel', 'change', 'status', 'search', 'link', 'remove']) {
    controls[key] = new Control();
  }
  controls.value.value = saved;
  const outputs = ['schema_uri', 'label', 'type', 'region', 'country'].map((key) => {
    const control = new Control();
    control.dataset.locationOutput = key;
    return control;
  });
  outputs[1].value = saved ? savedLabel : '';
  const element = {
    querySelector: (selector) => controls[selector.slice(15, -1)],
    querySelectorAll: () => outputs,
    ownerDocument: {
      documentElement: { lang: 'en-AU' }, defaultView: { Event },
      createElement: () => new Control()
    },
    dataset: {
      searchEndpoint: endpoint, invalidLink: 'invalid link', loading: 'loading',
      busy: 'busy', timeout: 'timeout', unavailable: 'unavailable',
      ready: 'ready', empty: 'empty', invalidQuery: 'invalid query',
      required: 'select a location', unconfigured: 'unconfigured', savedLabelHasContext
    }
  };
  const calls = [];
  const picker = new LocationPicker(element, (...args) => {
    calls.push(args);
    return fetcher ? fetcher(...args) : Promise.resolve({ ok: true, json: () => ({ items: [] }) });
  });
  return { picker, controls, outputs, calls };
}

function nextTick() {
  return new Promise((resolve) => setImmediate(resolve));
}

function pressEnter(control) {
  const event = new Event('keydown', { cancelable: true });
  Object.defineProperty(event, 'key', { value: 'Enter' });
  control.dispatchEvent(event);
  return event;
}

test('restores the saved label, and editing or typing makes no request', () => {
  const { controls, outputs, calls } = harness({ saved: 'https://www.openstreetmap.org/node/1' });
  assert.equal(controls.name.textContent, 'Saved place');
  assert.equal(controls.object.href, 'https://www.openstreetmap.org/node/1');
  assert.equal(outputs[0].value, 'https://www.openstreetmap.org/');
  assert.equal(controls.editor.hidden, true);
  controls.change.click();
  controls.query.value = 'Perth';
  controls.query.dispatchEvent(new Event('input'));
  controls.cancel.click();
  assert.equal(controls.value.value, 'https://www.openstreetmap.org/node/1');
  assert.equal(calls.length, 0);
});

test('Search and Enter are explicit, and same-name results show geographic context', async () => {
  const { controls, calls } = harness({ fetcher: async () => ({
    ok: true,
    json: () => ({ items: [
      { id: 'https://www.openstreetmap.org/node/1', label: 'Perth',
        type: 'city', region: 'Western Australia', country: 'Australia' },
      { id: 'https://www.openstreetmap.org/node/2', label: 'Perth',
        type: 'city', region: 'Scotland', country: 'United Kingdom' }
    ] })
  }) });
  controls.query.value = 'Perth';
  controls.search.click();
  await nextTick();
  assert.equal(calls.length, 1);
  assert.equal(calls[0][0], '/geography/search?q=Perth&language=en-AU');
  assert.equal(controls.results.children[0].children[0]['aria-label'],
    'Perth · city · Western Australia · Australia');
  assert.equal(controls.results.children[1].children[0]['aria-label'],
    'Perth · city · Scotland · United Kingdom');
  const click = new Event('click');
  Object.defineProperty(click, 'target', {
    value: { closest: () => controls.results.children[1].children[0] }
  });
  controls.results.dispatchEvent(click);
  assert.equal(controls.value.value, 'https://www.openstreetmap.org/node/2');
  assert.equal(controls.name.textContent, 'Perth');
  assert.equal(controls.context.textContent, 'city · Scotland · United Kingdom');
  controls.change.click();
  controls.query.value = 'Katoomba';
  assert.equal(pressEnter(controls.query).defaultPrevented, true);
  assert.equal(calls.length, 2);
});

test('formats a saved context label without changing its submitted value', () => {
  const { controls, outputs } = harness({
    saved: 'https://www.openstreetmap.org/node/1',
    savedLabel: 'Perth, Western Australia, Australia', savedLabelHasContext: ''
  });
  assert.equal(controls.name.textContent, 'Perth');
  assert.equal(controls.context.textContent, 'Western Australia, Australia');
  assert.equal(outputs[1].value, 'Perth, Western Australia, Australia');
});

test('validates direct entry, changes a location, and removes its saved metadata', () => {
  const { controls, outputs, calls } = harness({ saved: 'https://www.openstreetmap.org/node/1' });
  controls.change.click();
  controls.uri.value = 'https://nominatim.openstreetmap.org/ui/details.html?place_id=12';
  pressEnter(controls.uri);
  assert.equal(controls.status.textContent, 'invalid link');
  assert.equal(controls.value.value, 'https://www.openstreetmap.org/node/1');
  controls.uri.value = 'http://openstreetmap.org/way/42/';
  controls.link.click();
  assert.equal(controls.value.value, 'https://www.openstreetmap.org/way/42');
  assert.equal(outputs[0].value, 'https://www.openstreetmap.org/');
  assert.equal(outputs[1].value, '');
  controls.remove.click();
  assert.equal(controls.value.value, '');
  assert.ok(outputs.every((output) => !output.value));
  assert.equal(calls.length, 0);
  assert.equal(normalizeId('relation/0'), '');
  assert.equal(normalizeId('https://www.openstreetmap.org.evil.example/node/1'), '');
});

test('explains unavailable configuration and blocks pending unselected text', () => {
  const { controls, calls } = harness({ saved: 'https://www.openstreetmap.org/node/1', endpoint: '' });
  controls.change.click();
  assert.equal(controls.status.textContent, 'unconfigured');
  controls.query.value = 'Perth';
  controls.query.dispatchEvent(new Event('input'));
  controls.search.click();
  assert.equal(controls.status.textContent, 'unconfigured');
  assert.equal(controls.query.validationMessage, 'select a location');
  assert.equal(controls.value.value, 'https://www.openstreetmap.org/node/1');
  assert.equal(calls.length, 0);
  controls.cancel.click();
  assert.equal(controls.query.validationMessage, '');
});

test('ignores a stale response after editing the query or removing a row', async () => {
  let finish;
  const { controls, calls, picker } = harness({
    fetcher: () => new Promise((resolve) => { finish = resolve; })
  });
  controls.query.value = 'Perth';
  controls.search.click();
  controls.query.value = 'Other';
  controls.query.dispatchEvent(new Event('input'));
  assert.equal(calls[0][1].signal.aborted, true);
  finish({ ok: true, json: () => ({ items: [{ id: 'https://www.openstreetmap.org/node/1' }] }) });
  await nextTick();
  assert.equal(controls.results.children.length, 0);
  controls.search.click();
  picker.destroy();
  assert.equal(calls[1][1].signal.aborted, true);
});

test('reports empty, rate limited, timed out, and unavailable searches', async () => {
  for (const [status, message] of [[200, 'empty'], [429, 'busy'], [504, 'timeout'], [503, 'unavailable']]) {
    const { controls } = harness({ fetcher: async () => ({
      ok: status === 200, status, json: () => ({ items: [] })
    }) });
    controls.query.value = 'Perth';
    controls.search.click();
    await nextTick();
    assert.equal(controls.status.textContent, message);
  }
});

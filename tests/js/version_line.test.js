// SPDX-License-Identifier: Apache-2.0
// Copyright Contributors to the ODPi Egeria project.
// node --test tests/js/version_line.test.js   (run by tests/test_version_line.py)
'use strict';
const test = require('node:test');
const assert = require('node:assert');
const path = require('node:path');
const V = require(path.resolve(__dirname, '../../compose-configs/egeria-quickstart/PyegeriaWebHandler/static/version-line.js'));

test('a released version names itself and links to its own release page', () => {
  const l = V.versionLine({ version: '6.4.1', status: 'released' });
  assert.strictEqual(l.text, 'Egeria Workspaces 6.4.1');
  assert.strictEqual(l.href, 'https://github.com/odpi/egeria-workspaces/releases/tag/v6.4.1');
});

test('a two-part release keeps its two parts in the tag', () => {
  assert.strictEqual(V.versionLine({ version: '6.4', status: 'released' }).href, 'https://github.com/odpi/egeria-workspaces/releases/tag/v6.4');
});

test('a development version says so and links to the releases page, so the link is not dead', () => {
  const l = V.versionLine({ version: '7.0', status: 'development' });
  assert.strictEqual(l.text, 'Egeria Workspaces 7.0 development');
  assert.strictEqual(l.href, 'https://github.com/odpi/egeria-workspaces/releases');
});

test('an unknown status is shown as development, never as a release', () => {
  const l = V.versionLine({ version: '6.4.1', status: 'final' });
  assert.ok(l.text.endsWith('development'));
  assert.ok(!l.href.includes('/tag/'));
});

test('a missing or odd version shows nothing rather than a wrong number', () => {
  assert.strictEqual(V.versionLine(null), null);
  assert.strictEqual(V.versionLine({}), null);
  assert.strictEqual(V.versionLine({ version: '6.4.1"><script>', status: 'released' }), null);
  assert.strictEqual(V.versionLine({ version: '', status: 'released' }), null);
});

function fakeDoc() {
  const label = { textContent: '' };
  const attrs = {};
  const link = { setAttribute: (k, v) => { attrs[k] = v; } };
  return { attrs, label, doc: { getElementById: (id) => (id === 'ws-version' ? label : id === 'ws-release-notes' ? link : null) } };
}

test('fill writes the words as text and sets the link', () => {
  const { doc, label, attrs } = fakeDoc();
  V.fill(doc, { version: '6.4.1', status: 'released' });
  assert.strictEqual(label.textContent, 'Egeria Workspaces 6.4.1');
  assert.strictEqual(attrs.href, 'https://github.com/odpi/egeria-workspaces/releases/tag/v6.4.1');
});

test('load asks only this server, and a failed fetch leaves the page as it was', async () => {
  const { doc, label, attrs } = fakeDoc();
  const asked = [];
  await new Promise((resolve) => {
    V.load(doc, (url) => { asked.push(url); setTimeout(resolve, 5); return Promise.reject(new Error('down')); });
  });
  assert.deepStrictEqual(asked, ['/static/workspaces-version.json']);
  assert.strictEqual(label.textContent, '');
  assert.deepStrictEqual(attrs, {});
});

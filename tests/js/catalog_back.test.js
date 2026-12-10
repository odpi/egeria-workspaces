// SPDX-License-Identifier: Apache-2.0
// Copyright Contributors to the ODPi Egeria project.
// node --test tests/js/catalog_back.test.js   (run by tests/test_catalog_back.py)
'use strict';
const test = require('node:test');
const assert = require('node:assert');
const path = require('node:path');
const B = require(path.resolve(__dirname, '../../compose-configs/egeria-quickstart/PyegeriaWebHandler/static/catalog-back.js'));

const LAYOUT = B.originOf('data-assets', { tab: 'directory-layouts', guid: 'L1', label: 'Pressure runs layout' });
const nav = (o) => Object.assign({ guid: 'F1', section: 'data-assets', tab: 'data-stores', displayName: 'A folder' }, o);

test('a View from a layout records the layout as the place to go back to', () => {
  const s = B.pushOrigin([], LAYOUT, nav());
  assert.deepStrictEqual(s, [LAYOUT]);
  assert.strictEqual(B.backLabel(s[0]), '← Back to Pressure runs layout');
});

test('Back restores the same section, tab and selection', () => {
  assert.deepStrictEqual(B.restoreTarget(LAYOUT),
    { section: 'data-assets', tab: 'directory-layouts', displayName: 'Pressure runs layout', guid: 'L1' });
});

test('a list with nothing selected comes back to the tab, with no guid', () => {
  const o = B.originOf('data-assets', { tab: 'directory-layouts' });
  assert.ok(!('guid' in B.restoreTarget(o)));
  assert.strictEqual(B.backLabel(o, 'Directory Layouts', 'Data Assets'), '← Back to Directory Layouts');
  assert.strictEqual(B.backLabel(B.originOf('x'), '', 'Data Assets'), '← Back to Data Assets');
});

test('nothing is recorded from the home page, a repeat, or a View to the same place', () => {
  assert.deepStrictEqual(B.pushOrigin([], B.originOf('', {}), nav()), []);
  const s = B.pushOrigin([], LAYOUT, nav());
  assert.strictEqual(B.pushOrigin(s, LAYOUT, nav()), s);
  assert.deepStrictEqual(B.pushOrigin([], LAYOUT, { guid: 'L1', section: 'data-assets', tab: 'directory-layouts' }), []);
});

test('views stack, and the browser Back walks them one at a time', () => {
  const second = B.originOf('data-assets', { tab: 'data-stores', guid: 'F1', label: 'A folder' });
  let s = B.pushOrigin([], LAYOUT, nav());
  s = B.pushOrigin(s, second, nav({ guid: 'R1', section: 'governance', tab: 'rules' }));
  assert.strictEqual(s.length, 2);
  let r = B.popTo(s, 1);                                   // history depth 1: back from depth 2
  assert.deepStrictEqual(r.restore, second); assert.strictEqual(r.stack.length, 1);
  r = B.popTo(r.stack, 0);
  assert.deepStrictEqual(r.restore, LAYOUT); assert.strictEqual(r.stack.length, 0);
});

test('Forward (a depth beyond the stack) restores nothing', () => {
  const s = B.pushOrigin([], LAYOUT, nav());
  assert.strictEqual(B.popTo(s, 1).restore, null);
  assert.strictEqual(B.popTo(s, 5).restore, null);
  assert.strictEqual(B.popTo([], 0).restore, null);
});

test('every history entry the Catalog pushes restores a real place, even after other sections were chosen', () => {
  const a = B.originOf('data-assets', { tab: 'directory-layouts', guid: 'L1', label: 'Layout' });
  const b = B.originOf('glossary', { guid: 'T1', label: 'Term' });
  const stack = B.pushOrigin(B.pushOrigin([], a, nav()), b, nav({ section: 'processes', guid: 'P1' }));
  for (let d = 0; d < stack.length; d++) {
    const r = B.popTo(stack, d);
    assert.ok(r.restore && r.restore.section, `history depth ${d} restores a place`);
  }
});

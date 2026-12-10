// SPDX-License-Identifier: Apache-2.0
// Copyright Contributors to the ODPi Egeria project.
// node --test tests/js/egeria_diagrams.test.js   (run by tests/test_egeria_diagrams_js.py)
'use strict';
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..', '..');
const D = require(path.join(ROOT, 'compose-configs/egeria-quickstart/PyegeriaWebHandler/static/egeria-diagrams.js'));
const FIX = path.join(ROOT, 'tests/fixtures/portal_diagrams');
const fixture = (n) => fs.readFileSync(path.join(FIX, n), 'utf8');

function realPele() {   // the vendored file itself, in a bare context: Pele needs no DOM to draw
  const ctx = {}; vm.createContext(ctx);
  vm.runInContext(fs.readFileSync(path.join(ROOT, 'portal-vendor/pele@1.13.0/pele.min.js'), 'utf8') + ';this.pele = pele', ctx);
  return ctx.pele;
}
const GOOD_SVG = '<svg xmlns="http://www.w3.org/2000/svg"><g><text>Hello</text></g></svg>';
const SRC = 'flowchart TD\nA["Hello"] --> B["World"]';

function make(over) {
  const calls = { pele: 0, kroki: [], sanitize: [] };
  const deps = Object.assign({
    setting: () => Promise.resolve('pele'),
    loadPele: () => Promise.resolve({ render: () => { calls.pele++; return { svg: GOOD_SVG }; } }),
    kroki: (s) => { calls.kroki.push(s); return Promise.resolve(GOOD_SVG); },
    sanitize: (svg) => { calls.sanitize.push(svg); return 'SANITISED:' + svg; },
  }, over);
  return { r: D.create(deps), calls };
}

test('Pele draws by default and the SVG is sanitised', async () => {
  const { r, calls } = make();
  const res = await r.render(SRC);
  assert.strictEqual(res.via, 'pele'); assert.strictEqual(res.note, '');
  assert.ok(res.svg.startsWith('SANITISED:')); assert.strictEqual(calls.kroki.length, 0);
});

for (const [name, peleOut] of [
  ['throws', () => { throw new Error('boom'); }],
  ['returns nothing', () => ({})],
  ['returns an empty string', () => ({ svg: '' })],
  ['returns a placeholder', () => ({ svg: '<svg><text>Maximum Text size in diagram exceeded</text></svg>' })],
  ['draws no labels for a diagram with nodes', () => ({ svg: '<svg><rect width="1" height="1"/></svg>' })],
]) {
  test(`falls back to Kroki when Pele ${name}, and says so`, async () => {
    const { r, calls } = make({ loadPele: () => Promise.resolve({ render: peleOut }) });
    const res = await r.render(SRC);
    assert.strictEqual(res.via, 'kroki'); assert.match(res.note, /backup renderer \(Kroki\)/);
    assert.strictEqual(calls.kroki.length, 1); assert.ok(res.svg.startsWith('SANITISED:'));
  });
}

test('falls back to Kroki when the Pele script does not load', async () => {
  const { r } = make({ loadPele: () => Promise.reject(new Error('the Pele script did not load')) });
  const res = await r.render(SRC);
  assert.strictEqual(res.via, 'kroki'); assert.match(res.note, /did not load/);
});

test('rejects with both reasons, never a placeholder, when neither can draw', async () => {
  const { r } = make({
    loadPele: () => Promise.resolve({ render: () => { throw new Error('pele says no'); } }),
    kroki: () => Promise.reject(new Error('Kroki said 502')),
  });
  await assert.rejects(r.render(SRC), (e) => /Pele: pele says no/.test(e.message) && /Kroki: Kroki said 502/.test(e.message));
});

test('a Kroki placeholder (mermaid error picture) is not accepted either', async () => {
  const { r } = make({
    loadPele: () => Promise.reject(new Error('x')),
    kroki: () => Promise.resolve('<svg><text>Syntax error in text</text></svg>'),
  });
  await assert.rejects(r.render(SRC), /placeholder/);
});

test('the Kroki setting always asks Kroki and never loads Pele', async () => {
  let loaded = 0;
  const { r, calls } = make({ setting: () => Promise.resolve('kroki'), loadPele: () => { loaded++; return Promise.resolve({}); } });
  const res = await r.render(SRC);
  assert.strictEqual(res.via, 'kroki'); assert.strictEqual(res.note, ''); assert.strictEqual(loaded, 0); assert.strictEqual(calls.kroki.length, 1);
});

test('the Kroki setting reports Kroki failing, without Pele as a backup', async () => {
  const { r } = make({ setting: () => Promise.resolve('kroki'), kroki: () => Promise.reject(new Error('too large')) });
  await assert.rejects(r.render(SRC), /Kroki\) could not draw this diagram: too large/);
});

test('an unreadable setting is the default, Pele', async () => {
  const { r } = make({ setting: () => Promise.reject(new Error('offline')) });
  assert.strictEqual((await r.render(SRC)).via, 'pele');
  const { r: r2 } = make({ setting: () => Promise.resolve('nonsense') });
  assert.strictEqual((await r2.render(SRC)).via, 'pele');
});

test('dark pages: Kroki output is flagged for a light panel, Pele output is not', async () => {
  const k = make({ loadPele: () => Promise.reject(new Error('x')) });
  assert.strictEqual((await k.r.render(SRC, { theme: 'dark' })).light, true);
  assert.strictEqual((await make().r.render(SRC, { theme: 'dark' })).light, false);
});

// ── hostile labels ──────────────────────────────────────────────────────────────────────────────────────────────────
const HOSTILE = [
  '---', 'title: "<img src=x onerror=alert(1)> title"', '---', 'flowchart TD',
  '1@{ shape: rect, label: "*T* **<img src=x onerror=alert(1)>** <script>alert(2)</script> <a href=\\"javascript:alert(3)\\">x</a>" }',
  '2@{ shape: rect, label: "ok" }',
  '1 -->|"<svg onload=alert(4)>"| 2',
  'click 1 "javascript:alert(5)" "tip" _blank',
  'click 2 "https://example.org" "tip" _blank',
].join('\n');

function assertInert(svg) {
  assert.ok(!/<script/i.test(svg), 'no <script> element');
  assert.ok(!/<img/i.test(svg), 'no <img> element');
  assert.ok(!/<[^>]*\son[a-z]+\s*=/i.test(svg), 'no tag carries an on* attribute');
  assert.ok(!/javascript:/i.test(svg), 'no javascript: link');
  assert.ok(!/<foreignObject/i.test(svg), 'no foreignObject');
}

test('Pele (the vendored file) draws a hostile label as text, not as markup', () => {
  const out = realPele().render(HOSTILE).svg;
  assertInert(out);
  assert.ok(out.includes('&lt;'), 'the label is shown, escaped');
});

test('the same source through the shared function is inert even before the sanitiser', async () => {
  const pele = realPele();
  const { r, calls } = make({ loadPele: () => Promise.resolve(pele) });
  const res = await r.render(HOSTILE);
  assert.strictEqual(res.via, 'pele'); assertInert(calls.sanitize[0]);
});

test('Kroki path: Egeria names are escaped before mermaid.js reads them, and its SVG is sanitised', async () => {
  const { r, calls } = make({ setting: () => Promise.resolve('kroki'), kroki: (s) => { calls.kroki.push(s); return Promise.resolve('<svg onload="x()"><script>y()</script><text>t</text></svg>'); } });
  const res = await r.render('flowchart TD\n1@{ shape: rect, label: "*T* **<img src=x onerror=alert(1)>**" }\n1 --> 1');
  assert.ok(calls.kroki[0].includes('&lt;img'), 'the < in the name is escaped for mermaid.js');
  assert.ok(!calls.kroki[0].includes('<img'));
  assert.strictEqual(calls.sanitize.length, 1, 'Kroki output goes through the sanitiser');
  assert.ok(res.svg.startsWith('SANITISED:'));
});

// ── real shapes and size ────────────────────────────────────────────────────────────────────────────────────────────
for (const f of ['flowchart_solution_blueprint.mmd', 'flowchart_isc.mmd', 'mindmap_digital_product.mmd', 'pie_account_types.mmd']) {
  test(`real Egeria diagram ${f} draws through Pele`, async () => {
    const { r } = make({ loadPele: () => Promise.resolve(realPele()) });
    const res = await r.render(fixture(f));
    assert.strictEqual(res.via, 'pele', res.note);
  });
}

function bigFlowchart(nodes) {
  const lines = ['flowchart TD'];
  for (let i = 0; i < nodes; i++) lines.push(`n${i}@{ shape: rect, label: "*Type* **Element number ${i} with a longish name**" }`);
  for (let i = 1; i < nodes; i++) lines.push(`n${i - 1} -->|"link ${i}"| n${i}`);
  return lines.join('\n');
}

test('a diagram over 50,000 characters: Pele refuses it at its default limit but draws it with the Portal limits', async () => {
  const src = bigFlowchart(600);
  assert.ok(src.length > 50000, `source is ${src.length} characters`);
  const pele = realPele();
  assert.throws(() => pele.render(src), /longer than the limit of 50000/);
  const { r } = make({ loadPele: () => Promise.resolve(pele) });
  const res = await r.render(src);
  assert.strictEqual(res.via, 'pele', res.note);
});

test('long element names are drawn whole (Pele wraps rather than clips)', () => {
  const name = 'A very long element name that goes on and on ' .repeat(4).trim();
  const svg = realPele().render(`flowchart TD\nA@{ shape: rect, label: "*Type* **${name}**" }\nA --> B`).svg;
  const text = svg.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');
  for (const word of ['A very long element name', 'goes on and on']) assert.ok(text.includes(word), word);
  assert.strictEqual((text.match(/goes on and on/g) || []).length, 4, 'every repeat is present');
});

test('escapeShapeLabels keeps a directory layout pattern and escapes markup in names', () => {
  const out = D.escapeShapeLabels('1@{ shape: rect, label: "*T* **run_{n:\\d+} <id>**" }');
  assert.ok(out.includes('&lt;id>'));
  assert.ok(out.includes('run\\\\_'), 'underscore escaped for markdown');
});

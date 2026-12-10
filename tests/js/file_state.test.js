// SPDX-License-Identifier: Apache-2.0
// Copyright Contributors to the ODPi Egeria project.
// node --test tests/js/file_state.test.js   (run by tests/test_file_state.py)
'use strict';
const test = require('node:test');
const assert = require('node:assert');
const path = require('node:path');
const F = require(path.resolve(__dirname, '../../compose-configs/egeria-quickstart/PyegeriaWebHandler/static/file-state.js'));

const cls = (relevanceClass, extra) => [{ typeName: 'ContentRelevance', properties: Object.assign({ relevanceClass }, extra) }];

test('no classification shows nothing: not judged is not primary', () => {
  assert.deepStrictEqual(F.fileStateBadges([]), []);
  assert.deepStrictEqual(F.fileStateBadges(undefined), []);
  assert.strictEqual(F.fileStateLine([]), null);
  assert.strictEqual(F.relevanceOf([{ typeName: 'ZoneMembership', properties: {} }]), null);
});

test('primary shows no badge, but the card still says what Egeria recorded', () => {
  assert.deepStrictEqual(F.fileStateBadges(cls('primary', { confidence: '90' })), []);
  assert.strictEqual(F.fileStateLine(cls('primary', { confidence: '90' })).text, 'primary (90% sure)');
});

test('a class shows as its own word, in grey, with the basis in the title', () => {
  const [b] = F.fileStateBadges(cls('scratch', { basis: 'contentRelevanceRule: 30-scratch', confidence: '50' }));
  assert.strictEqual(b.label, 'scratch'); assert.strictEqual(b.tone, 'grey');
  assert.match(b.title, /scratch/); assert.match(b.title, /30-scratch/);
});

test('a ContentRelevance with no class says nothing we can show', () => {
  assert.deepStrictEqual(F.fileStateBadges([{ typeName: 'ContentRelevance', properties: {} }]), []);
  assert.strictEqual(F.fileStateLine([{ typeName: 'ContentRelevance', properties: { relevanceClass: '  ' } }]), null);
});

test('confidence arrives as a string and is parsed; 0, missing or junk is "confidence not given", never 0% sure', () => {
  assert.strictEqual(F.fileStateLine(cls('generated', { confidence: '70' })).text, 'generated (70% sure)');
  for (const c of ['0', 0, undefined, '', 'n/a', null]) {
    const line = F.fileStateLine(cls('generated', { confidence: c }));
    assert.strictEqual(line.text, 'generated (confidence not given)', String(c));
    assert.ok(!/0% sure/.test(line.text));
    assert.strictEqual(line.confidence, null);
  }
});

test('the line carries the basis as written', () => {
  assert.strictEqual(F.fileStateLine(cls('generated', { basis: 'contentRelevanceRule: 40-generated-files', confidence: '70' })).basis,
    'contentRelevanceRule: 40-generated-files');
});

const b = (label) => ({ key: label, label });

test('file state comes before zones, which come before other classifications, and the cap is 3', () => {
  const r = F.capBadges([b('scratch')], [b('zone-a'), b('zone-b')], [b('Confidentiality'), b('Anchors')]);
  assert.deepStrictEqual(r.shown.map((x) => x.label), ['scratch', 'zone-a', 'zone-b']);
  assert.strictEqual(r.more, 2);
});

test('+N names what was cut, so nothing is dropped silently', () => {
  const r = F.capBadges([b('scratch')], [b('z1'), b('z2')], [b('Confidentiality')]);
  assert.strictEqual(r.more, 1);
  assert.strictEqual(r.moreTitle, 'Also: Confidentiality');
});

test('nothing is cut, no +N, when there are three or fewer', () => {
  const r = F.capBadges([b('archive')], [b('z')], []);
  assert.strictEqual(r.more, 0); assert.strictEqual(r.moreTitle, '');
});

test('filter options: one per class found, none when nothing is classified', () => {
  const items = [{ classifications: cls('scratch') }, { classifications: cls('scratch') }, { classifications: cls('archive') },
                 { classifications: [] }, {}];
  assert.deepStrictEqual(F.filterOptions(items).map((o) => o.key), ['ContentRelevance:archive', 'ContentRelevance:scratch']);
  assert.deepStrictEqual(F.filterOptions([{ classifications: [] }]), []);
});

test('a class filter matches only that class; an unclassified item matches none of them', () => {
  assert.strictEqual(F.matchesFilterKey(cls('scratch'), 'ContentRelevance:scratch'), true);
  assert.strictEqual(F.matchesFilterKey(cls('archive'), 'ContentRelevance:scratch'), false);
  assert.strictEqual(F.matchesFilterKey([], 'ContentRelevance:scratch'), false);
  assert.strictEqual(F.matchesFilterKey(cls('scratch'), 'Confidentiality'), null, 'not a relevance key: the caller decides');
});

test('attention counts scratch, intermediate and archive only, out of everything loaded', () => {
  const items = [].concat(Array(2).fill({ classifications: cls('scratch') }), [{ classifications: cls('archive') }],
    [{ classifications: cls('intermediate') }], [{ classifications: cls('generated') }, { classifications: cls('primary') }],
    Array(31).fill({ classifications: [] }));
  const a = F.attention(items);
  assert.strictEqual(a.total, 4); assert.strictEqual(a.of, 37);
  assert.deepStrictEqual(a.parts.map((p) => [p.relevanceClass, p.count, p.key]),
    [['scratch', 2, 'ContentRelevance:scratch'], ['intermediate', 1, 'ContentRelevance:intermediate'], ['archive', 1, 'ContentRelevance:archive']]);
});

test('nothing needing attention gives a zero total, so no line is drawn', () => {
  assert.strictEqual(F.attention([{ classifications: cls('generated') }, { classifications: [] }]).total, 0);
  assert.strictEqual(F.attention([]).total, 0);
});

test('two relevance keys list BOTH classes (OR); an item has one class, so AND would always be empty', () => {
  const keys = ['ContentRelevance:scratch', 'ContentRelevance:archive'];
  assert.strictEqual(F.matchesAnyRelevance(cls('scratch'), keys), true);
  assert.strictEqual(F.matchesAnyRelevance(cls('archive'), keys), true);
  assert.strictEqual(F.matchesAnyRelevance(cls('generated'), keys), false);
  assert.strictEqual(F.matchesAnyRelevance([], keys), false, 'an unclassified item matches no class');
});

test('no relevance key selected means no relevance restriction; other keys are split off for AND', () => {
  assert.strictEqual(F.matchesAnyRelevance([], ['Confidentiality']), true);
  assert.deepStrictEqual(F.splitKeys(['Confidentiality', 'ContentRelevance:scratch', 'ZoneMembership:z']),
    { relevance: ['ContentRelevance:scratch'], other: ['Confidentiality', 'ZoneMembership:z'] });
});

test('the confidence parses as a number (Egeria sends 70) or a string ("70")', () => {
  assert.strictEqual(F.fileStateLine(cls('generated', { confidence: 70 })).text, 'generated (70% sure)');
  assert.strictEqual(F.fileStateLine(cls('generated', { confidence: '70' })).text, 'generated (70% sure)');
});

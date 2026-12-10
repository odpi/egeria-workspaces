// SPDX-License-Identifier: Apache-2.0
// Copyright Contributors to the ODPi Egeria project.
//
// File state on The Catalog's Data Assets: what Egeria says about a file's content, from its ContentRelevance
// classification (relevanceClass, basis, confidence). Pure functions; tech-catalog.html draws what they return.
//
// Absence rules: an element with NO ContentRelevance has not been judged, which is not "primary": it shows nothing.
// "primary" shows no badge either. A confidence that is missing or 0 is "confidence not given", never "0% sure".
(function (root, factory) {
  var api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.FileState = api;
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var CLASS_NAME = 'ContentRelevance';
  // The classes that need a look (the attention line counts these).
  var ATTENTION = ['scratch', 'intermediate', 'archive'];
  var MAX_BADGES = 3;

  function relevanceOf(classifications) {
    var c = (classifications || []).filter(function (x) { return x && x.typeName === CLASS_NAME; })[0];
    if (!c) return null;
    var p = c.properties || {};
    var cls = String(p.relevanceClass || '').trim();
    if (!cls) return null;                       // a ContentRelevance with no class says nothing we can show
    var n = Number(p.confidence);                // values arrive as strings: "70", "0"
    return { relevanceClass: cls, basis: String(p.basis || '').trim(), confidence: isFinite(n) && n > 0 ? n : null };
  }

  // The badges the file's state adds to a row. Nothing for "primary" or for no classification.
  function fileStateBadges(classifications) {
    var r = relevanceOf(classifications);
    if (!r || r.relevanceClass.toLowerCase() === 'primary') return [];
    return [{ key: 'ContentRelevance', label: r.relevanceClass, tone: 'grey',
              title: 'Content relevance: ' + r.relevanceClass + (r.basis ? ' (' + r.basis + ')' : '') }];
  }

  // Row badges: file state first, then zones, then other classifications, at most `max`. The rest are counted ("+N")
  // with a title naming them, so nothing is dropped silently. `zones`/`others` are {key, label, ...} the caller built.
  function capBadges(fileState, zones, others, max) {
    max = max || MAX_BADGES;
    var all = (fileState || []).concat(zones || [], others || []);
    var shown = all.slice(0, max), hidden = all.slice(max);
    return { shown: shown, hidden: hidden, more: hidden.length,
             moreTitle: hidden.length ? 'Also: ' + hidden.map(function (b) { return b.label; }).join(', ') : '' };
  }

  // The card's File state line.
  function fileStateLine(classifications) {
    var r = relevanceOf(classifications);
    if (!r) return null;
    var sure = r.confidence === null ? 'confidence not given' : r.confidence + '% sure';
    return { text: r.relevanceClass + ' (' + sure + ')', basis: r.basis, relevanceClass: r.relevanceClass,
             confidence: r.confidence };
  }

  // Filter options: one per class found ("relevance: scratch"), key "ContentRelevance:<class>".
  function filterKey(cls) { return CLASS_NAME + ':' + cls; }

  function filterOptions(items) {
    var seen = {}, out = [];
    (items || []).forEach(function (item) {
      var r = relevanceOf(item.classifications);
      if (r && !seen[r.relevanceClass]) {
        seen[r.relevanceClass] = true;
        out.push({ key: filterKey(r.relevanceClass), label: 'relevance: ' + r.relevanceClass, zone: false, relevance: true });
      }
    });
    return out.sort(function (a, b) { return a.label.localeCompare(b.label); });
  }

  // Does an item match a filter key from filterOptions? (null when the key is not a relevance key.)
  function matchesFilterKey(classifications, key) {
    if (String(key).indexOf(CLASS_NAME + ':') !== 0) return null;
    var r = relevanceOf(classifications);
    return !!r && r.relevanceClass === key.slice(CLASS_NAME.length + 1);
  }

  // The selected filter keys, split: the ContentRelevance class keys (an item has ONE class, so these combine with OR:
  // "scratch" and "archive" lists both) and every other key (these combine with AND, as before).
  function splitKeys(keys) {
    var rel = [], other = [];
    (keys || []).forEach(function (k) { (String(k).indexOf(CLASS_NAME + ':') === 0 ? rel : other).push(k); });
    return { relevance: rel, other: other };
  }

  // True when the item's class is any of the selected relevance keys (true when none is selected).
  function matchesAnyRelevance(classifications, keys) {
    var rel = splitKeys(keys).relevance;
    if (!rel.length) return true;
    return rel.some(function (k) { return matchesFilterKey(classifications, k) === true; });
  }

  // The attention line: how many of the loaded items are scratch, intermediate or archive.
  function attention(items) {
    var counts = {}, total = 0;
    (items || []).forEach(function (item) {
      var r = relevanceOf(item.classifications);
      if (r && ATTENTION.indexOf(r.relevanceClass) !== -1) { counts[r.relevanceClass] = (counts[r.relevanceClass] || 0) + 1; total++; }
    });
    var parts = ATTENTION.filter(function (c) { return counts[c]; })
      .map(function (c) { return { relevanceClass: c, count: counts[c], key: filterKey(c) }; });
    return { total: total, of: (items || []).length, parts: parts };
  }

  return { relevanceOf: relevanceOf, fileStateBadges: fileStateBadges, capBadges: capBadges, fileStateLine: fileStateLine,
           filterOptions: filterOptions, matchesFilterKey: matchesFilterKey, splitKeys: splitKeys, matchesAnyRelevance: matchesAnyRelevance, attention: attention, filterKey: filterKey,
           ATTENTION: ATTENTION, MAX_BADGES: MAX_BADGES };
});

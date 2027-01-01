// SPDX-License-Identifier: Apache-2.0
// Copyright Contributors to the ODPi Egeria project.
// The footer's version line: "Egeria Workspaces <version>" and a "Release notes" link.
// Reads /static/workspaces-version.json from this same server (the one place that holds the version); it calls no other site.
// A released version links to its own page on GitHub. A development version says so and links to the releases page, so no link is dead.
// Pure logic: tests/js/version_line.test.js (run by tests/test_version_line.py).
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.WorkspacesVersionLine = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  var RELEASES = 'https://github.com/odpi/egeria-workspaces/releases';

  // info: {version, status}. status "released" or "development". Anything else is shown as development.
  function versionLine(info) {
    var version = info && typeof info.version === 'string' ? info.version.trim() : '';
    if (!/^[0-9]+(\.[0-9]+)*$/.test(version)) return null;   // nothing to say is better than a wrong number
    var released = info.status === 'released';
    return {
      text: 'Egeria Workspaces ' + version + (released ? '' : ' development'),
      href: released ? RELEASES + '/tag/v' + version : RELEASES,
      released: released
    };
  }

  function fill(doc, info) {
    var line = versionLine(info);
    if (!line) return;
    var label = doc.getElementById('ws-version');
    var link = doc.getElementById('ws-release-notes');
    if (label) label.textContent = line.text;
    if (link) link.setAttribute('href', line.href);
  }

  function load(doc, fetchFn) {
    if (!doc.getElementById('ws-version') || typeof fetchFn !== 'function') return;
    fetchFn('/static/workspaces-version.json', { cache: 'no-cache' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (info) { if (info) fill(doc, info); })
      .catch(function () { /* the link keeps pointing at the releases page */ });
  }

  if (typeof document !== 'undefined' && typeof fetch === 'function') {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { load(document, fetch); });
    else load(document, fetch);
  }
  return { versionLine: versionLine, fill: fill, load: load, RELEASES: RELEASES };
});

// SPDX-License-Identifier: Apache-2.0
// Copyright Contributors to the ODPi Egeria project.
//
// The Catalog's "Back": where a View took you from, so one click (or the browser's Back button) returns to the same
// section, tab and selection. Pure functions; tech-catalog.html keeps the stack in state and calls these.
//
//   origin = { section, tab, guid, displayName }     where the user was
//   stack  = [origin, ...]                            oldest first; the top is where Back goes
(function (root, factory) {
  var api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.CatalogBack = api;
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  // Where the user is now. `view` is what the open view published (guid, label, tab); empty parts stay empty.
  function originOf(section, view) {
    view = view || {};
    return { section: section || '', tab: view.tab || '', guid: view.guid || '', displayName: view.label || '' };
  }

  function sameSpot(a, b) {
    return !!a && !!b && (a.section || '') === (b.section || '') && (a.tab || '') === (b.tab || '') && (a.guid || '') === (b.guid || '');
  }

  // The spot a View is heading to, in the same shape as an origin.
  function targetOf(nav) {
    return { section: nav.section || '', tab: nav.tab || '', guid: nav.guid || '', displayName: nav.displayName || '' };
  }

  // The stack after a View from `origin` to `nav`. Nothing is added when there was no place to come from (the home
  // page), when the View goes nowhere new, or when the origin is already on top (a repeat of the same click).
  function pushOrigin(stack, origin, nav) {
    stack = stack || [];
    if (!origin || !origin.section) return stack;
    if (sameSpot(origin, targetOf(nav))) return stack;
    if (stack.length && sameSpot(stack[stack.length - 1], origin)) return stack;
    return stack.concat([origin]);
  }

  // What Back restores: the navTarget for the origin (no guid when only the section/tab was open).
  function restoreTarget(origin) {
    var t = { section: origin.section, tab: origin.tab || undefined, displayName: origin.displayName || undefined };
    if (origin.guid) t.guid = origin.guid;
    return t;
  }

  // The words on the link.
  function backLabel(origin, tabLabel, sectionLabel) {
    return '← Back to ' + (origin.displayName || tabLabel || sectionLabel || 'where you were');
  }

  // The browser's Back/Forward: `depth` is the history entry's depth (0 = the page as loaded). Going back to depth d
  // restores stack[d] and keeps stack[0..d-1]; a depth at or beyond the stack (Forward) restores nothing.
  function popTo(stack, depth) {
    depth = depth | 0;
    if (depth < 0 || depth >= stack.length) return { stack: stack, restore: null };
    return { stack: stack.slice(0, depth), restore: stack[depth] };
  }

  return { originOf: originOf, sameSpot: sameSpot, pushOrigin: pushOrigin, restoreTarget: restoreTarget, backLabel: backLabel, popTo: popTo };
});

/* SPDX-License-Identifier: Apache-2.0
 * Copyright Contributors to the ODPi Egeria project.
 *
 * The Catalog > Data Assets > Directory Layouts: the tab (DirectoryLayoutsView: Folders, then Layouts) and the folder card
 * (FolderLayoutCard, also on a folder's details in Data Stores). Loaded by tech-catalog.html after
 * egeria-shared-ui.js; shared by quickstart and freshstart. Backend: directory_layout_handler.py.
 *
 * No annotation GUID is kept or shown: Egeria may merge and delete annotations (odpi/egeria#9499).
 *
 * View ↗ (slice 1b) follows the Portal's convention: the button resolves an element's type to the pane that shows it
 * (tech-catalog.html `_resolveTypeToNav`, passed in as `resolveNav`) and opens it through `onNavigate`, deep-linked by
 * GUID. A type no pane shows gets the button disabled, with the reason as its tooltip, never hidden.
 * What is open in the tab is kept in the browser's history (history.state.dl) and address (dlLinkTo), so Back works and a
 * folder's result can be shared as a link. tech-catalog.html opens such a link, and counts `dlSteps` in its own Back.
 * The part between dl-words:begin and dl-words:end runs under node in tests: keep it free of hooks. */

/* dl-words:begin */
var DL_NO_LAYOUTS = 'No directory layouts are defined yet. Add one with the Dr.Egeria directory layout commands, ' +
  'or run a folder survey with layoutAnalysis = VALIDATE_OR_PROPOSE.';
var DL_NO_RULE = 'No rule uses this layout: surveys report conformance but raise no actions.';
var DL_NOT_CHECKED = 'Not yet checked by a survey.';
var DL_ACTIONS_NOT_KNOWN = 'No requests for action are marked below because which ones are current isn’t known. ' +
  'This does not mean none were raised.';
var DL_NO_DATE_HINT = 'No dated survey report could be read for this result. Open the folder for details.';
var DL_KINDS = { MISSING_REQUIRED: 'Missing required', UNEXPECTED_FILE: 'Unexpected file',
  UNEXPECTED_DIRECTORY: 'Unexpected directory', TOO_MANY: 'Too many' };

function dlDate(s) {
  var t = s ? Date.parse(s) : NaN;
  if (isNaN(t)) return 'date not known';
  return new Date(t).toISOString().slice(0, 16).replace('T', ' ') + ' UTC';
}

// How a layout is used, for the list. Unread links are "not read", never "no rule" or "0 folders".
function dlUseText(item) {
  if (item.useRead === null) return 'How it is used: counting…';   // still being read: never "0 folders"
  if (!item.useRead) return 'How it is used: not read';
  var kinds = [];
  if (item.shared) kinds.push('Shared through a rule');
  // Never "private": a layout linked straight to a folder restricts nobody (governance zones do that).
  if (item.private) kinds.push(!item.shared && item.folderCount === 1 ? 'This folder only' : 'Linked directly to a folder');
  if (!kinds.length) kinds.push('Not used by a rule or a folder');
  var mode = !item.ruleCount ? 'no rule' : (item.enforcementMode || 'enforcement mode not recorded') +
    (item.ruleCount > 1 ? ' (' + item.ruleCount + ' rules)' : '');
  var n = item.folderCount;
  var asOf = dlRememberedText(item) ? ' · ' + dlRememberedText(item) : '';
  return kinds.join(' · ') + ' · ' + mode + ' · ' + n + (n === 1 ? ' folder' : ' folders') + asOf;
}

// "as of HH:MM (remembered)" when the counts or the rule and folder lists came from an earlier request.
function dlRememberedText(x) {
  if (!x || !x.useRemembered || !x.useReadAt) return '';
  return 'as of ' + new Date(x.useReadAt * 1000).toTimeString().slice(0, 5) + ' (remembered)';
}

function dlCardinality(seg) {
  // Egeria reads a missing "required" as true and a missing "multiple" as false.
  return [seg.required === false ? 'optional' : 'required', seg.multiple === true ? 'many' : 'one'];
}

function dlPatternMeaning(pattern) {
  var parts = [];
  var re = /\{([^{}:]+)(?::((?:[^{}]|\{[^{}]*\})*))?\}/g, m;
  while ((m = re.exec(pattern || ''))) parts.push(m[1] + ' = ' + (m[2] ? 'any text matching ' + m[2] : 'any text'));
  return parts.length ? 'A name of this form, where ' + parts.join('; ') : 'Exactly this name';
}

// A folder row's conformance and violation cells. "0" appears only when a finding exists and lists none.
function dlRowFindings(f) {
  if (!f || f.status === 'not-read') return ['Not read', 'Not read'];
  if (f.status === 'not-checked' || f.status === 'no-layout') return [DL_NOT_CHECKED, '—'];
  if (f.status === 'unreadable') return ['A result could not be read', 'Not known'];
  if (f.status === 'order-not-known') return ['Latest result not known', 'Not known'];
  var score = typeof f.score === 'number' ? f.score + '%' : 'Score not recorded';
  var count = typeof f.violationCount === 'number' ? String(f.violationCount) : 'Not recorded';
  return [score, count + ' (' + dlDate(f.lastConfirmed) + ')'];
}

// Tooltip for a folder row that shows "date not known"; null when the row needs none.
function dlRowHint(f) {
  return f && f.status === 'checked' && dlDate(f.lastConfirmed) === 'date not known' ? DL_NO_DATE_HINT : null;
}

function dlHeadline(latest) {
  var out = typeof latest.score === 'number' ? latest.score + '% conform' : 'Conformance score not recorded';
  if (latest.conformingCount !== null && latest.checkedCount !== null)
    out += ' (' + latest.conformingCount + ' of ' + latest.checkedCount + ' checked)';
  var n = latest.violationCount;
  return out + (typeof n === 'number' ? ', ' + n + (n === 1 ? ' problem' : ' problems') : ', problems not recorded');
}

// The name Egeria stores for a layout or rule. With only a qualified name, all of it: its parts have no fixed order.
function dlNameOf(qualifiedName, known) {
  var hit = (known || []).filter(function(k) { return k && k.qualifiedName === qualifiedName && k.displayName; })[0];
  return hit ? hit.displayName : (qualifiedName || '');
}

// How problems in a folder are treated, from its own answer: the mode its latest check recorded, else its rule's own now;
// '' when neither says.
function dlFolderMode(answer) {
  var latest = ((answer && answer.findings) || {}).latest, rule = ((answer && answer.layout) || {}).rule;
  return (latest && latest.enforcementMode) || (rule && rule.enforcementMode) || '';
}

// What the rule means for someone reading the result. `mode` is dlFolderMode's.
function dlModeSentence(mode, hasRule) {
  if (mode === 'advisory') return 'Advisory: problems are reported, and nobody is asked to act.';
  if (mode === 'enforced') return 'Enforced: each problem also becomes a request for action.';
  if (!hasRule && !mode) return 'No rule applies to this folder: problems are reported, and nobody is asked to act.';
  return mode ? 'Enforcement mode “' + mode + '” is not one this page knows.' : 'Whether anyone is asked to act is not recorded.';
}

// Said instead of an empty Action column.
function dlNoActionText(latest, violationsKnown) {
  if (violationsKnown === false) return DL_ACTIONS_NOT_KNOWN;
  return latest.enforcementMode === 'advisory' ? 'No action was requested, because the rule is advisory.'
    : 'No action was requested for these problems.';
}

// ── Allowed names: Egeria's "a | b/ | c_{n:[0-9]+}" as a list to read. Nothing is made up: the pattern part is only left
// out, or written as the wildcard it is, and what was stored stays one click away.
function dlSplitExpected(text) {
  var out = [], cur = '', depth = 0, t = String(text || '');
  for (var i = 0; i < t.length; i++) {
    if (t[i] === '{') depth++;
    if (t[i] === '}') depth--;
    if (depth <= 0 && t.substr(i, 3) === ' | ') { out.push(cur); cur = ''; i += 2; } else cur += t[i];
  }
  return out.concat(cur ? [cur] : []);
}

// "[^/]*\.step" is the wildcard "*.step"; null when the regex is more than fixed text and wildcards.
function dlWildcard(regex) {
  var out = '', rest = regex, m;
  while (rest) {
    if ((m = /^\[\^\/\]\*/.exec(rest))) out += '*';
    else if ((m = /^\[\^\/\](?![*+?{])/.exec(rest))) out += '?';
    else if ((m = /^(?:\\([^A-Za-z0-9])|([A-Za-z0-9_\- ]))(?![*+?{])/.exec(rest))) out += m[1] || m[2];
    else return null;
    rest = rest.slice(m[0].length);
  }
  return out || null;
}

// A layout published from a profile accepts the names the profile never judges as one {ignored:…} entry for folders and one for files (pyegeria).
function dlIgnoredWords(pattern) {
  var m = /^\{ignored(?:_file)?:.*\}(\/?)$/.exec(pattern || '');
  return m ? (m[1] ? 'folder' : 'file') + ' names that aren’t checked' : null;
}

function dlReadableName(pattern) {
  return String(pattern || '').replace(/\{([^{}:]+)(?::((?:[^{}]|\{[^{}]*\})*))?\}/g, function(all, name, regex) {
    return (regex && dlWildcard(regex)) || '{' + name + '}';
  });
}

// [{shown, full}], one per allowed name. Two that would read the same are shown in full, so they stay apart.
function dlAllowedNames(expected) {
  var full = dlSplitExpected(expected);
  var shown = full.map(function(f) { return dlIgnoredWords(f) || dlReadableName(f); });
  return full.map(function(f, i) {
    var twin = !dlIgnoredWords(f) && shown.some(function(s, j) { return j !== i && s === shown[i] && full[j] !== f; });
    return { shown: twin ? f : shown[i], full: f };
  });
}

function dlNothingAllowed(expected) {
  return { 'no files': 'No files are allowed here', 'no directories': 'No folders are allowed here' }[expected] || null;
}

// ── The Folders view, from each layout's use (names) and each folder's own result (problems).
// One row per folder, with every layout it is linked to; `applied` is the one Egeria checks it against.
function dlFolderRows(layouts) {
  var by = {}, rows = [];
  function row(f) {
    if (!by[f.guid]) { by[f.guid] = { guid: f.guid, displayName: f.displayName, path: f.path || '', applied: [], also: [] }; rows.push(by[f.guid]); }
    return by[f.guid];
  }
  (layouts || []).forEach(function(l) {
    (l.folders || []).forEach(function(f) { row(f).applied.push({ guid: l.guid, displayName: l.displayName }); });
    (l.alsoLinked || []).forEach(function(f) { row(f).also.push({ displayName: l.displayName }); });
  });
  return rows.sort(function(a, b) { return a.displayName.toLowerCase() < b.displayName.toLowerCase() ? -1 : 1; });
}

// The folder's layouts. The mode is from the folder's own answer, so it is left out until that is read: a layout may have
// several rules, each with its own mode, and a folder linked directly has none.
function dlFolderLayoutsText(row, answer) {
  var read = answer && answer.state === 'read' && answer.layout;
  var out = row.applied.map(function(l) {
    if (!read || read.guid !== l.guid) return l.displayName;
    return l.displayName + ' · ' + (dlFolderMode(answer) || (read.rule ? 'enforcement mode not recorded' : 'no rule'));
  });
  if (row.also.length) out.push('also linked to ' + row.also.map(function(l) { return l.displayName; }).join(', '));
  return out.join(' · ');
}

function dlMatches(q, texts) {
  return !q || texts.some(function(t) { return String(t || '').toLowerCase().indexOf(q) !== -1; });
}

// A folder's problem count, from its own result: undefined while it is being read. Never "0" for something not measured.
function dlProblemState(r) {
  if (r === undefined) return { kind: 'counting', words: 'counting…' };
  var f = (r && r.findings) || {}, n = f.latest && f.latest.violationCount;
  if (!r || r.state !== 'read') return { kind: 'unknown', words: 'problems not read' };
  if (f.status === 'not-checked' || f.status === 'no-layout') return { kind: 'unknown', words: 'not yet checked' };
  if (f.status !== 'checked') return { kind: 'unknown', words: 'latest result not known' };
  if (typeof n !== 'number') return { kind: 'unknown', words: 'problems not recorded' };
  return n ? { kind: 'problems', words: n + (n === 1 ? ' problem' : ' problems') } : { kind: 'none', words: 'no problems' };
}

// What "only with problems" leaves out without knowing it is free of problems.
function dlLeftOutText(rows, results) {
  var c = { counting: 0, unknown: 0 };
  rows.forEach(function(r) { var k = dlProblemState(results[r.guid]).kind; if (k in c) c[k]++; });
  var out = [];
  if (c.counting) out.push(c.counting + (c.counting === 1 ? ' folder is' : ' folders are') + ' still being counted');
  if (c.unknown) out.push(c.unknown + (c.unknown === 1 ? ' folder has' : ' folders have') + ' no known count');
  return out.length ? 'Not shown: ' + out.join(', and ') + '.' : '';
}

// Why the list of folders may be missing some: layouts whose folders are still being read, or could not be.
function dlFoldersIncomplete(layouts, capped) {
  var reading = layouts.filter(function(l) { return l.useRead === null; }).length;
  var failed = layouts.filter(function(l) { return l.useRead === false; }).map(function(l) { return l.displayName; });
  var out = [];
  if (reading) out.push('Still reading the folders of ' + reading + (reading === 1 ? ' layout…' : ' layouts…'));
  if (failed.length) out.push('This list is incomplete: the folders of ' + failed.join(', ') + ' could not be read.');
  if (capped) out.push('This list is incomplete: only the first ' + layouts.length + ' layouts were read.');
  return out;
}

// The first three folders of a layout, for its row in the Layouts view.
function dlFirstFolders(item) {
  var f = item.folders || [];
  if (!f.length) return '';
  return f.slice(0, 3).map(function(x) { return x.displayName; }).join(', ') + (f.length > 3 ? ' and ' + (f.length - 3) + ' more' : '');
}

// Whether an address is a link to a folder's result; `tab` is where its type would otherwise open.
function dlIsFolderResultLink(search, tab) {
  return tab === 'data-stores' && new URLSearchParams(search || '').get('view') === 'folder-layout';
}

// Where the browser's Back or Forward leads, for tech-catalog.html: to `restore`, the place a View came from, when there is
// one; else to this tab when the history entry was made in it and the tab is not on screen (it then shows what that entry
// had open). null: nothing to change.
function dlPlaceInHistory(state, onScreen, restore) {
  if (restore) return restore;
  return state && state.dl && !onScreen ? { section: 'data-assets', tab: 'directory-layouts' } : null;
}

// The address of what is open: a folder's result here (`view` tells it from the folder's own page), or a layout.
function dlLinkTo(pathname, open) {
  if (!open || !(open.folder || open.layout)) return pathname + '#data-assets';
  return pathname + '?guid=' + encodeURIComponent(open.folder || open.layout) + (open.folder ? '&view=folder-layout' : '') + '#data-assets';
}

function dlDatesText(x) {
  return 'Found ' + dlDate(x.found) + ', last confirmed ' + dlDate(x.lastConfirmed) +
    ', by ' + (x.producer || 'engine not known') + '.';
}

// View ↗: where an element opens, or why it can't. `nav` is what _resolveTypeToNav gave (null for none).
var DL_NO_PANE = { FileFolder: 'No pane shows folders yet', DataFolder: 'No pane shows folders yet',
  DirectorySchemaType: 'No pane shows directory layouts yet' };
function dlViewTarget(item, nav, canNavigate) {
  if (!item || !item.guid) return { enabled: false, reason: 'This element has no GUID to open' };
  if (!nav) return { enabled: false, reason: DL_NO_PANE[item.typeName] || ('No pane shows a ' + (item.typeName || 'element') + ' yet') };
  if (!canNavigate) return { enabled: false, reason: 'Opening another pane is not available here' };
  var target = { guid: item.guid, displayName: item.displayName || item.qualifiedName || item.guid };
  for (var k in nav) target[k] = nav[k];
  return { enabled: true, reason: 'Open ' + target.displayName + ' in its own pane', target: target };
}

// One rule detail's words when it has no value: never blank, never zero.
function dlAbsentText(detail) {
  if (!detail || detail.state === 'not-read') return 'couldn’t read';
  if (detail.state === 'not-recorded') return 'not recorded';
  return null;
}

// "Latest check of a folder: …", or "not checked yet": Egeria keeps no record of a rule's own runs.
function dlLastCheckText(totals) {
  if (!totals) return 'Latest check of a folder: couldn’t read';
  if (totals.lastCheck) return 'Latest check of a folder: ' + dlDate(totals.lastCheck);
  return totals.following ? 'Not checked yet: no folder following this layout has a dated check.'
    : 'Not checked yet: no folder follows this layout.';
}

// The totals across folders, each a count that leads to its list (`filter` names the rows it shows; `count` is how
// many rows that is, and a count of 0 is plain text, not a button). Conform and violations are shown only once a
// folder has been checked: before that their zeros would not be measured ones.
function dlTotalsParts(t) {
  if (!t) return [];
  var n = function(x, one, many) { return x + ' ' + (x === 1 ? one : many); };
  var parts = [{ key: 'following', filter: 'all', count: t.following, words: n(t.following, 'folder follows it', 'folders follow it') }];
  if (!t.following) return parts;
  if (t.checked) {
    parts.push({ key: 'conforming', filter: 'conforming', count: t.conforming, words: n(t.conforming, 'conforms', 'conform') });
    parts.push({ key: 'violations', filter: 'violations', count: t.withViolations,
      words: n(t.violations, 'violation', 'violations') + ' in all, in ' + n(t.withViolations, 'folder', 'folders') });
  } else {
    parts.push({ key: 'noneChecked', filter: null, count: 0, words: 'none checked yet' });
  }
  if (t.violationsNotRecorded) parts.push({ key: 'unrecorded', filter: 'unrecorded', count: t.violationsNotRecorded,
    words: n(t.violationsNotRecorded, 'folder’s', 'folders’') + ' violations not recorded' });
  if (t.notChecked && t.checked) parts.push({ key: 'notChecked', filter: 'notChecked', count: t.notChecked,
    words: n(t.notChecked, 'not checked yet', 'not checked yet') });
  if (t.notPlaced) parts.push({ key: 'notPlaced', filter: 'notPlaced', count: t.notPlaced,
    words: n(t.notPlaced, 'whose latest result is not known', 'whose latest result is not known') });
  if (t.notRead) parts.push({ key: 'notRead', filter: 'notRead', count: t.notRead, words: n(t.notRead, 'not read', 'not read') });
  return parts;
}

// Which folder rows a totals filter shows.
function dlFolderInFilter(f, filter) {
  var fi = (f && f.findings) || {};
  var checked = fi.status === 'checked', n = fi.violationCount;
  return { all: true, conforming: checked && n === 0, violations: checked && typeof n === 'number' && n > 0,
    unrecorded: checked && typeof n !== 'number', notChecked: fi.status === 'not-checked' || fi.status === 'no-layout',
    notPlaced: fi.status === 'order-not-known' || fi.status === 'unreadable',
    notRead: !fi.status || fi.status === 'not-read' }[filter || 'all'];
}

// Violations over time for one folder row: against the check before the latest, where one exists.
function dlTrendText(findings) {
  var fi = findings || {}, before = (fi.earlier || [])[0];
  if (fi.status !== 'checked' || typeof fi.violationCount !== 'number' || !before) return '';
  if (typeof before.violationCount !== 'number') return 'earlier count not recorded';
  var d = fi.violationCount - before.violationCount;
  var how = d < 0 ? 'down from ' : d > 0 ? 'up from ' : 'the same as ';
  return how + before.violationCount + ' on ' + dlDate(before.date) +
    ((fi.earlier || []).length > 1 ? ' (' + fi.earlier.length + ' earlier checks)' : '');
}

function dlFindingsStatusText(status) {
  return { 'not-checked': DL_NOT_CHECKED,
    'unreadable': 'A conformance result exists but does not say which layout it checked, so it is not shown.',
    'order-not-known': 'Several results exist, but no dated survey report could be read, so the latest is not known.',
  }[status] || null;
}
/* dl-words:end */

var _DL_HDR = { fontWeight: 700, fontSize: 13, margin: '18px 0 8px', paddingBottom: 5, borderBottom: '1px solid var(--border)', color: 'var(--accent)' };

function _dlNote(text, color) {
  return React.createElement('div', { style: { padding: '6px 0', color: color || 'var(--dim)', fontSize: 12, overflowWrap: 'anywhere' } }, text);
}

function _dlBadge(text, color) {
  return React.createElement('span', { key: text, style: { fontSize: 10, fontWeight: 600, padding: '1px 7px', borderRadius: 10,
    border: '0.5px solid ' + (color || 'var(--border)'), color: color || 'var(--dim)', whiteSpace: 'nowrap' } }, text);
}

// A table with draggable column widths (makeResizableCols: no hooks, so any number per render).
function _dlTable(headers, widths, rows) {
  var rz = makeResizableCols(headers.length, widths);
  var cell = { padding: '5px 8px', fontSize: 12, borderBottom: '1px solid var(--border)', verticalAlign: 'top', textAlign: 'left', overflowWrap: 'anywhere' };
  return React.createElement('div', { style: { overflowX: 'auto' } },
    React.createElement('table', { style: { borderCollapse: 'collapse', width: '100%', tableLayout: 'fixed' } },
      resizableColgroup(rz),
      React.createElement('thead', null, React.createElement('tr', null, headers.map(function(h, i) {
        return React.createElement('th', { key: i, style: Object.assign({}, cell, { color: 'var(--dim)', position: 'relative' }) },
          h, colResizeHandle(rz.onResizeDown, i));
      }))),
      React.createElement('tbody', null, rows.map(function(r) {
        return React.createElement('tr', { key: r.key, onClick: r.onClick, style: r.onClick ? { cursor: 'pointer' } : undefined },
          r.cells.map(function(c, i) { return React.createElement('td', { key: i, style: cell }, c); }));
      }))));
}

// The Portal's View ↗ button (tech-catalog.html's annotation card), or the same button disabled with its reason.
function _dlViewButton(item, nav) {
  var v = dlViewTarget(item, nav.resolveNav ? nav.resolveNav(item.typeName, item.superTypeNames || []) : null, !!nav.onNavigate);
  return React.createElement('button', {
    title: v.reason, disabled: !v.enabled, 'data-dl-view': item.typeName || '',
    onClick: function(e) { e.stopPropagation(); if (v.enabled) nav.onNavigate(v.target); },
    style: { fontSize: 10, padding: '2px 7px', borderRadius: 4, border: '1px solid rgba(96,165,250,.4)',
             background: 'rgba(96,165,250,.08)', color: v.enabled ? 'var(--accent)' : 'var(--dim)',
             cursor: v.enabled ? 'pointer' : 'not-allowed', flexShrink: 0, opacity: v.enabled ? 1 : 0.6 } }, 'View ↗');
}

function _dlFetch(url, creds) {
  return egeriaFetch(url, creds).then(function(r) {
    return r.json().catch(function() { return {}; }).then(function(d) {
      if (!r.ok) {
        var e = new Error(typeof d.detail === 'string' ? d.detail : 'HTTP ' + r.status);
        e.status = r.status;
        throw e;
      }
      return d;
    });
  });
}

function _useDlJson(url, creds, attempt) {
  var _s = React.useState({ loading: true, data: null, error: '' }), s = _s[0], set = _s[1];
  React.useEffect(function() {
    // creds is null until a persona is chosen or Connect is used: egeriaFetch then lets the server use its
    // defaults, as the other Catalog views do. Waiting for creds here left "Loading…" on screen for good.
    var cancelled = false;
    set({ loading: true, data: null, error: '' });
    _dlFetch(url, creds)
      .then(function(d) { if (!cancelled) set({ loading: false, data: d, error: '' }); })
      .catch(function(e) { if (!cancelled) set({ loading: false, data: null, error: e.message }); });
    return function() { cancelled = true; };
  }, [url, creds, attempt]);
  return s;
}

function _dlSegments(segments, depth) {
  return (segments || []).reduce(function(out, seg, i) {
    var dir = seg.segmentType === 'directory';
    out.push({ key: seg.guid || seg.qualifiedName || depth + '-' + i, cells: [
      React.createElement('span', { title: dlPatternMeaning(seg.namePattern), style: { paddingLeft: depth * 18 } },
        (dir ? '📁 ' : '📄 '), React.createElement('code', null, (seg.namePattern || seg.displayName || '') + (dir ? '/' : ''))),
      React.createElement('span', { style: { display: 'flex', gap: 5, flexWrap: 'wrap' } }, dlCardinality(seg).map(function(t) { return _dlBadge(t); })),
      seg.artifactRole || '',
    ] });
    return out.concat(_dlSegments(seg.children, depth + 1));
  }, []);
}

// The allowed names, one per line; the stored pattern is one click away when it says more.
function _dlExpected(text) {
  if (!text) return '';
  var none = dlNothingAllowed(text);
  if (none) return none;
  var list = dlAllowedNames(text);
  return React.createElement('div', { 'data-dl-expected': '' },
    list.map(function(n, i) { return React.createElement('div', { key: i }, React.createElement('code', null, n.shown)); }),
    list.some(function(n) { return n.shown !== n.full; }) && React.createElement('details', { style: { marginTop: 3 } },
      React.createElement('summary', { style: { fontSize: 11, cursor: 'pointer', color: 'var(--dim)' } }, 'Full pattern'),
      list.map(function(n, i) { return React.createElement('div', { key: i, style: { fontSize: 11 } }, React.createElement('code', null, n.full)); })));
}

function _dlViolationsTable(rows, openRow, setOpenRow, ruleNames) {
  var out = [];
  var acted = rows.some(function(v) { return v.action; });   // no Action column when no action was requested
  rows.forEach(function(v, i) {
    var key = v.violationType + '|' + v.path + '|' + i;
    out.push({ key: key, onClick: v.action ? function() { setOpenRow(openRow === key ? '' : key); } : undefined, cells: [
      React.createElement('code', null, v.path || '(folder itself)'), DL_KINDS[v.violationType] || v.violationType || 'not recorded',
      _dlExpected(v.expectedPattern),
    ].concat(acted ? [v.action ? _dlBadge((openRow === key ? '▾ ' : '▸ ') + 'action requested', '#fbbf24') : ''] : []) });
    if (v.action && openRow === key) out.push({ key: key + '-a', cells: [
      v.action.summary, v.action.actionRequested, 'Rule: ' + (dlNameOf(v.action.ruleViolated, ruleNames) || 'not recorded'),
      'Raised by ' + (v.action.producer || 'not recorded') + (v.action.offendingPath ? ' on ' + v.action.offendingPath : ''),
    ] });
  });
  return acted ? _dlTable(['Path', 'Kind', 'Allowed here', 'Action'], ['30%', '16%', '36%', '18%'], out)
    : _dlTable(['Path', 'Kind', 'Allowed here'], ['38%', '18%', '44%'], out);
}

// Copies the address of a folder's result, and says whether it worked.
function _DlCopyLink({ folderGuid }) {
  var _c = React.useState(''), said = _c[0], setSaid = _c[1];
  return React.createElement('button', { 'data-dl-copy-link': '', title: 'Copy a link that opens this result',
    onClick: function() {
      copyToClipboard(window.location.origin + dlLinkTo(window.location.pathname, { folder: folderGuid }))
        .then(function(ok) { setSaid(ok ? 'Link copied' : 'Couldn’t copy the link'); setTimeout(function() { setSaid(''); }, 2500); });
    }, style: { fontSize: 11 } }, said || 'Copy link');
}

// The folder card. `embedded`: inside a folder's details, where "follows no layout" is a single line.
function FolderLayoutCard({ folderGuid, creds, embedded, onNavigate, resolveNav }) {
  var nav = { onNavigate: onNavigate, resolveNav: resolveNav };
  var _a = React.useState(0), attempt = _a[0], setAttempt = _a[1];
  var _o = React.useState(''), openRow = _o[0], setOpenRow = _o[1];
  var _h = React.useState(false), showHistory = _h[0], setShowHistory = _h[1];
  var s = _useDlJson('/api/tech-catalog/folders/' + encodeURIComponent(folderGuid) + '/layout', creds, attempt);
  if (s.loading) return _dlNote('Reading the directory layout…');
  if (s.error) return React.createElement('div', null, _dlNote('Couldn’t read this folder’s layout: ' + s.error, '#f87171'),
    React.createElement('button', { onClick: function() { setAttempt(attempt + 1); } }, '↻ Try again'));
  var d = s.data;
  if (d.state !== 'read') return _dlNote(d.words, '#fbbf24');
  var layout = d.layout, f = d.findings, latest = f.latest;
  var rule = layout && layout.rule;
  var mode = dlFolderMode(d);
  var bound = layout && (layout.binding || []).map(function(v) {
    return v === 'Schema' ? 'directly (Schema)' : 'through the rule (GovernedBy)';
  });
  var history = (f.history || []).length + (f.resolved || []).length + (f.earlierLayouts || []).length;
  return React.createElement('div', { className: 'dl-folder-card', style: { minWidth: 0, overflowWrap: 'anywhere' } },
    !embedded && React.createElement('div', { style: { display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' } },
      React.createElement('span', { style: { fontSize: 16, fontWeight: 700 } }, d.folder.displayName), _dlViewButton(d.folder, nav),
      React.createElement(_DlCopyLink, { folderGuid: folderGuid })),
    !embedded && d.folder.path && _dlNote(d.folder.path),
    // On a folder's own details (embedded), View ↗ leads to its layout on the Directory Layouts tab.
    embedded && layout && layout.guid && React.createElement('div', { style: { display: 'flex', justifyContent: 'flex-end' } },
      _dlViewButton({ guid: layout.guid, typeName: 'DirectorySchemaType',
        displayName: layout.displayName || layout.qualifiedName }, nav)),
    layout
      ? React.createElement('div', { 'data-dl-follows': '', style: { padding: '6px 0', fontSize: 12 } },
          'Follows ', React.createElement('strong', null, layout.displayName || layout.qualifiedName), '. ' + dlModeSentence(mode, !!rule),
          // The folder's own Schema layout takes precedence over a rule's.
          React.createElement('div', { style: { color: 'var(--dim)', fontSize: 11, marginTop: 2 } }, 'Linked ' + (bound[0] || 'in a way not recorded') +
            (rule ? ' · rule ' + (rule.displayName || rule.qualifiedName) : '') +
            (rule && latest && latest.enforcementMode && rule.enforcementMode && rule.enforcementMode !== latest.enforcementMode
              ? ' · the rule is now ' + rule.enforcementMode : '')))
      : _dlNote('This folder follows no directory layout.'),
    layout && dlFindingsStatusText(f.status) && _dlNote(dlFindingsStatusText(f.status), '#fbbf24'),
    latest && React.createElement('div', null,
      React.createElement('div', { style: _DL_HDR }, 'Latest conformance'),
      _dlNote(dlHeadline(latest), 'var(--text)'),
      latest.rule && !(rule && rule.qualifiedName === latest.rule) && _dlNote('Checked under the rule ' + latest.rule + '.'),
      _dlNote(dlDatesText(latest)),
      !latest.violationsListed ? _dlNote('The result does not list its violations.', '#fbbf24')
        : f.violations.length ? React.createElement('div', null,
            // Unmarked rows must not read as "no actions raised".
            f.violationsKnown === false ? _dlNote(DL_ACTIONS_NOT_KNOWN, '#fbbf24')
              : !f.violations.some(function(v) { return v.action; }) && _dlNote(dlNoActionText(latest, f.violationsKnown)),
            _dlViolationsTable(f.violations, openRow, setOpenRow, [rule]))
        : _dlNote('The finding lists no violations.'),
      latest.expression && React.createElement('details', null,
        React.createElement('summary', { style: { fontSize: 12, cursor: 'pointer' } }, 'Layout checked'),
        React.createElement('pre', { style: { fontSize: 11, whiteSpace: 'pre-wrap' } }, latest.expression))),
    (f.notes || []).map(function(n) { return React.createElement(React.Fragment, { key: n }, _dlNote(n, '#fbbf24')); }),
    f.proposed && React.createElement('div', null,
      React.createElement('div', { style: _DL_HDR }, 'Proposed layout'),
      _dlNote(typeof f.proposed.homogeneity === 'number' ? 'Homogeneity ' + f.proposed.homogeneity + '%.'
        : f.proposed.siblingDirectoryCount === 0 ? 'Homogeneity not measured: there were no sibling directories to compare with.'
        : 'Homogeneity not recorded.'),
      _dlNote(dlDatesText(f.proposed)),
      React.createElement('pre', { style: { fontSize: 11, whiteSpace: 'pre-wrap' } }, f.proposed.template || 'No template recorded.')),
    history > 0 && React.createElement('div', null,
      React.createElement('div', { style: Object.assign({ cursor: 'pointer' }, _DL_HDR), onClick: function() { setShowHistory(!showHistory); } },
        (showHistory ? '▾ ' : '▸ ') + 'History: ' + f.history.length + ' earlier ' + (f.history.length === 1 ? 'check' : 'checks')),
      showHistory && React.createElement('div', null,
        f.history.length > 0 && _dlTable(['Checked', 'By', 'Result'], ['34%', '33%', '33%'], f.history.map(function(h, i) {
          return { key: i, cells: [dlDate(h.date), h.producer || 'engine not known', h.same ? 'The same as now' : 'A different result'] };
        })),
        f.resolved.length > 0 && React.createElement('div', null, _dlNote('Resolved: not reported by the latest check'),
          _dlTable(['Path', 'Kind', 'Summary', 'Last reported'], ['22%', '18%', '38%', '22%'], f.resolved.map(function(v, i) {
            return { key: i, cells: [v.relativePath, DL_KINDS[v.violationType] || v.violationType, v.summary, dlDate(v.lastConfirmed)] };
          }))),
        f.earlierLayouts.length > 0 && React.createElement('div', null, _dlNote('Results against other layouts'),
          _dlTable(['Layout', 'Score', 'Violations', 'Last confirmed'], ['34%', '16%', '16%', '34%'], f.earlierLayouts.map(function(v, i) {
            return { key: i, cells: [v.layoutStandard, typeof v.score === 'number' ? v.score + '%' : 'not recorded',
              typeof v.violationCount === 'number' ? v.violationCount : 'not recorded', dlDate(v.lastConfirmed)] };
          }))))),
    _dlNote('Only the findings Egeria returns to you are shown.'));
}

function _dlLine(label, value) {
  return React.createElement('div', { style: { fontSize: 12, padding: '2px 0', overflowWrap: 'anywhere' } },
    React.createElement('span', { style: { color: 'var(--dim)' } }, label + ': '), value);
}

// What Egeria holds about one rule beyond its name and mode (handler `rule_details`).
function _dlRuleDetails(r, nav) {
  var d = r.details || {};
  var absent = function(x) { return React.createElement('span', { style: { color: 'var(--dim)' } }, dlAbsentText(x)); };
  var fields = d.fields || {}, extra = d.additionalProperties || {};
  return React.createElement('div', { 'data-dl-rule-details': r.guid, style: { margin: '4px 0 0 0' } },
    _dlLine('Puts into effect', dlAbsentText(d.implements) ? absent(d.implements)
      : React.createElement('span', { style: { display: 'inline-flex', gap: 6, flexWrap: 'wrap', alignItems: 'center' } },
          d.implements.value.map(function(p) {
            return React.createElement('span', { key: p.guid, style: { display: 'inline-flex', gap: 4, alignItems: 'center' } },
              p.displayName, _dlViewButton(p, nav));
          }))),
    _dlLine('Owner', dlAbsentText(d.owner) ? absent(d.owner)
      : d.owner.value.owner + (d.owner.value.ownerType ? ' (' + d.owner.value.ownerType + ')' : '')),
    // ZoneMembership decides who can see the rule; where it applies is the folders linked with GovernedBy.
    _dlLine('Visible in zones', dlAbsentText(d.zones) ? absent(d.zones) : d.zones.value.join(', ')),
    _dlLine('What checks it', (d.checkedBy && d.checkedBy.words) || 'not recorded in Egeria'),
    fields.state === 'recorded'
      ? (fields.value || []).map(function(f) { return React.createElement(React.Fragment, { key: f.key }, _dlLine(f.label, f.value)); })
      : _dlLine('Governance fields', absent(fields)),
    fields.state === 'recorded' && (fields.notRecorded || []).length > 0 &&
      _dlLine('Not recorded', fields.notRecorded.join(', ')),
    _dlLine('Additional properties', dlAbsentText(extra) ? absent(extra)
      : React.createElement('ul', { style: { margin: '2px 0 0 16px', padding: 0 } }, extra.value.map(function(x) {
          return React.createElement('li', { key: x.key }, React.createElement('code', null, x.key), ': ' + x.value);
        }))));
}

function _DlLayoutDetail({ guid, creds, attempt, onNavigate, resolveNav, onOpenFolder }) {
  var nav = { onNavigate: onNavigate, resolveNav: resolveNav };
  // ↻ here (or on the list) reads the rules and folders again instead of the short-lived memory.
  var _rf = React.useState(0), refreshed = _rf[0], setRefreshed = _rf[1];
  var s = _useDlJson('/api/tech-catalog/directory-layouts/' + encodeURIComponent(guid) + (attempt || refreshed ? '?fresh=true' : ''),
    creds, attempt + '-' + refreshed);
  var _m = React.useState(false), graph = _m[0], setGraph = _m[1];
  var _t = React.useState('all'), shownFilter = _t[0], setShownFilter = _t[1];
  if (s.loading) return _dlNote('Loading…');
  if (s.error) return _dlNote('Couldn’t read this layout: ' + s.error, '#f87171');
  var d = s.data;
  if (d.state !== 'read') return _dlNote(d.words, '#fbbf24');
  var st = d.schemaType;
  return React.createElement('div', { style: { minWidth: 0, overflowWrap: 'anywhere' } },
    React.createElement('div', { style: { fontSize: 18, fontWeight: 700 } }, st.displayName || st.qualifiedName + ' ',
      React.createElement('button', { 'data-dl-refresh': '', title: 'Read this layout again', style: { marginLeft: 8 },
        onClick: function() { setRefreshed(refreshed + 1); } }, '↻')),
    dlRememberedText(d) && _dlNote('Rules and folders ' + dlRememberedText(d) + '. ↻ reads them again.'),
    st.description && _dlNote(st.description, 'var(--text)'),
    // Summary first: how the layout is doing, across all folders, before its structure and rule. Egeria keeps no
    // record of a rule's own runs, so the latest check is a folder's.
    _dlNote(dlLastCheckText(d.folderTotals), 'var(--text)'),
    React.createElement('div', { 'data-dl-totals': '', style: { display: 'flex', gap: 10, flexWrap: 'wrap', fontSize: 12 } },
      dlTotalsParts(d.folderTotals).map(function(p) {
        if (!p.count || !p.filter) return React.createElement('span', { key: p.key, 'data-dl-total-plain': p.key,
          style: { fontSize: 12, padding: '1px 6px', color: 'var(--dim)' } }, p.words);
        var on = shownFilter === p.filter;
        return React.createElement('button', { key: p.key, 'data-dl-total': p.filter, title: 'Show these folders below',
          onClick: function() { setShownFilter(on ? 'all' : p.filter); },
          style: { fontSize: 12, padding: '1px 6px', borderRadius: 4, cursor: 'pointer', background: 'transparent',
                   border: '1px solid ' + (on ? 'var(--accent)' : 'var(--border)'), color: on ? 'var(--accent)' : 'var(--text)' } }, p.words);
      })),
    React.createElement('div', { style: _DL_HDR }, 'Expected structure'),
    d.mermaidGraph && React.createElement('button', { onClick: function() { setGraph(!graph); } }, graph ? 'Show the tree' : 'Show the graph'),
    graph ? React.createElement(MermaidDiagram, { code: d.mermaidGraph, label: 'Directory layout' })
      : d.segments.length ? _dlTable(['Name pattern', 'Expectation', 'Artifact role'], ['52%', '28%', '20%'], _dlSegments(d.segments, 0))
      : _dlNote('This layout has no path segments.'),
    React.createElement('div', { style: _DL_HDR }, 'Rule'),
    d.rules.length === 0 ? _dlNote(DL_NO_RULE) : d.rules.map(function(r) {
      return React.createElement('div', { key: r.guid, style: { marginBottom: 8 } },
        React.createElement('div', { style: { fontSize: 13, fontWeight: 600 } }, r.displayName + ' ', _dlBadge(r.enforcementMode || 'mode not recorded')),
        r.description && _dlNote(r.description), _dlNote(r.modeWords), _dlRuleDetails(r, nav));
    }),
    React.createElement('div', { style: _DL_HDR }, 'Folders following this layout'),
    d.folders.length === 0 ? _dlNote('No folder follows this layout.')
      : !d.folders.some(function(f) { return dlFolderInFilter(f, shownFilter); }) ? _dlNote('No folder in this group.')
      : _dlTable(['Folder', 'Bound', 'Conformance', 'Violations', ''], ['28%', '20%', '18%', '24%', '10%'],
          d.folders.filter(function(f) { return dlFolderInFilter(f, shownFilter); }).map(function(f) {
          var cells = dlRowFindings(f.findings), hint = dlRowHint(f.findings), trend = dlTrendText(f.findings);
          // The row opens the folder's layout card here; View ↗ opens the folder in its own pane.
          return { key: f.guid, onClick: function() { onOpenFolder(f); }, cells: [
            React.createElement('span', { style: { color: 'var(--accent)', textDecoration: 'underline', cursor: 'pointer' },
              title: 'Show this folder’s result here' }, f.displayName),
            f.via === 'Schema' ? 'directly (Schema)' : 'through the rule (GovernedBy)', cells[0],
            React.createElement('span', null, hint ? React.createElement('span', { title: hint }, cells[1]) : cells[1],
              trend && React.createElement('div', { style: { fontSize: 11, color: 'var(--dim)' } }, trend)),
            _dlViewButton(f, nav)] };
        })));
}

// The problem counts of `rows`, each from the folder's own result, two at once. {folder GUID: answer, null when not read}.
function _useDlProblems(rows, creds, attempt) {
  var _r = React.useState({}), results = _r[0], setResults = _r[1];
  var seen = React.useRef({ asked: {} });
  var guids = rows.map(function(r) { return r.guid; }).join(' ');
  React.useEffect(function() {
    var live = seen.current = { asked: {} };
    setResults({});
    return function() { live.over = true; };
  }, [creds, attempt]);
  React.useEffect(function() {
    var live = seen.current;
    live.queue = guids ? guids.split(' ').filter(function(g) { return !live.asked[g]; }) : [];
    function one() {
      var g = live.queue.shift();
      if (live.over || g === undefined) return Promise.resolve();
      live.asked[g] = true;
      live.busy = (live.busy || 0) + 1;
      return _dlFetch('/api/tech-catalog/folders/' + encodeURIComponent(g) + '/layout', creds)
        .catch(function() { return null; })                         // could not be read: "problems not read", never 0
        .then(function(d) {
          live.busy--;
          if (!live.over) setResults(function(m) { var n = Object.assign({}, m); n[g] = d; return n; });
        }).then(one);
    }
    for (var i = live.busy || 0; i < 2; i++) one();
  }, [guids, creds, attempt]);
  return results;
}

function _dlListRow(guid, selected, onClick, title, lines) {
  return React.createElement('div', { key: guid, className: 'tree-item' + (guid === selected ? ' sel' : ''), 'data-dl-row': guid,
      onClick: onClick, style: { display: 'block', padding: '6px 10px', whiteSpace: 'normal', overflowWrap: 'anywhere' } },
    React.createElement('div', { style: { fontSize: 13 } }, title),
    lines.filter(Boolean).map(function(l, i) {
      return React.createElement('div', { key: i, style: { fontSize: 11, color: l.color || 'var(--dim)', marginTop: 2 } }, l.text || l);
    }));
}

function DirectoryLayoutsView({ creds, navTarget, onNavigate, resolveNav }) {
  var _w = useResizable(320, null, null, 'DirectoryLayoutsView.sideW'), sideW = _w[0], onDivDown = _w[1];
  var _q = React.useState(''), filter = _q[0], setFilter = _q[1];
  var _p = React.useState(false), onlyProblems = _p[0], setOnlyProblems = _p[1];
  // What is open: {folder, name, from: {guid, name} (the layout it was opened from)} or {layout}; null for nothing.
  var _o = React.useState(null), open = _o[0], setOpen = _o[1];
  var _v = React.useState('folders'), view = _v[0], setView = _v[1];
  function show(o) {
    setOpen(o && (o.folder || o.layout) ? o : null);
    if (o && (o.layout || o.from)) setView('layouts'); else if (o && o.folder) setView('folders');
  }
  // Open something from a click: a history entry of its own, so Back returns here. It keeps The Catalog's own depth.
  // The entry it starts from is marked as this tab's too (dl: {}, nothing open), so Back reaches it from anywhere.
  function go(o) {
    var st = history.state || {};
    if (!st.dl) history.replaceState(Object.assign({}, st, { dl: {} }), '');
    history.pushState(Object.assign({}, st, { dl: o, dlSteps: (st.dlSteps || 0) + 1 }), '', dlLinkTo(window.location.pathname, o));
    show(o);
  }
  // Arriving: what this history entry had open (Back, or a reload), else what a View ↗ or a link asked for.
  React.useEffect(function() {
    var st = history.state || {};
    if (st.dl) { show(st.dl); return; }
    if (!navTarget || !navTarget.guid || navTarget.tab !== 'directory-layouts') return;
    var o = navTarget.folderLayout ? { folder: navTarget.guid, name: navTarget.displayName } : { layout: navTarget.guid };
    history.replaceState(Object.assign({}, st, { dl: o }), '', dlLinkTo(window.location.pathname, o));
    show(o);
  }, [navTarget]);
  React.useEffect(function() {
    function onPop(ev) { show(ev.state && ev.state.dl); }
    window.addEventListener('popstate', onPop);
    window.__egeriaDirectoryLayoutsOnScreen = true;             // __egeriaNavTab keeps its value in sections without tabs
    return function() {
      window.removeEventListener('popstate', onPop);
      window.__egeriaDirectoryLayoutsOnScreen = false;
      // Leaving the tab: the address must not go on naming what was open here.
      var st = Object.assign({}, history.state);
      delete st.dl;
      if (/[?&]guid=/.test(window.location.search)) history.replaceState(st, '', dlLinkTo(window.location.pathname, null));
    };
  }, []);
  var _a = React.useState(0), attempt = _a[0], setAttempt = _a[1];
  // The list comes back at once with each layout's use still to be read; the counts are filled in one layout at a
  // time (two at once). A layout whose use is still being read says "counting…", never "0 folders".
  var s = _useDlJson('/api/tech-catalog/directory-layouts?counts=false' + (attempt ? '&fresh=true' : ''), creds, attempt);
  var data = s.data;
  var _u = React.useState({}), uses = _u[0], setUses = _u[1];
  var listed = data && data.state === 'read' ? data.items : [];
  React.useEffect(function() {
    setUses({});
    if (!listed.length) return;
    var cancelled = false, next = 0;
    function one() {
      if (cancelled || next >= listed.length) return Promise.resolve();
      var g = listed[next++].guid;
      return _dlFetch('/api/tech-catalog/directory-layouts/' + encodeURIComponent(g) + '/use' + (attempt ? '?fresh=true' : ''), creds)
        .catch(function() { return { useRead: false }; })           // could not be read: "not read", not a count
        .then(function(u) { if (!cancelled) setUses(function(m) { var n = Object.assign({}, m); n[g] = u; return n; }); })
        .then(one);
    }
    one(); one();
    return function() { cancelled = true; };
  }, [data, creds, attempt]);
  var items = listed.map(function(i) { return uses[i.guid] ? Object.assign({}, i, uses[i.guid]) : i; });
  var folders = dlFolderRows(items);
  var problems = _useDlProblems(folders, creds, attempt);
  var selected = open && (open.folder || open.layout);
  // The open element is published for the Promise/Memento toggle (the address) and for "Back" after a View.
  var openName = !open ? '' : open.folder ? ((folders.filter(function(f) { return f.guid === open.folder; })[0] || {}).displayName || open.name || '')
    : (items.filter(function(i) { return i.guid === open.layout; })[0] || {}).displayName || '';
  React.useEffect(function() {
    window.__egeriaNavExtra = selected ? { guid: selected, view: open.folder ? 'folder-layout' : null } : { view: null };
    window.__egeriaNavView = selected ? { guid: selected, label: openName } : {};
    return function() { window.__egeriaNavExtra = {}; window.__egeriaNavView = {}; };
  }, [selected || '', openName]);
  var q = filter.trim().toLowerCase();
  var foundFolders = folders.filter(function(f) {
    return dlMatches(q, [f.displayName, f.path].concat(f.applied.concat(f.also).map(function(l) { return l.displayName; })));
  });
  var shownFolders = onlyProblems ? foundFolders.filter(function(f) { return dlProblemState(problems[f.guid]).kind === 'problems'; }) : foundFolders;
  var shownLayouts = items.filter(function(i) {
    return dlMatches(q, [i.displayName].concat((i.folders || []).reduce(function(out, f) { return out.concat([f.displayName, f.path]); }, [])));
  });
  var isFolders = view === 'folders';
  var incomplete = isFolders ? dlFoldersIncomplete(items, data && data.capped) : [];
  var leftOut = isFolders && onlyProblems ? dlLeftOutText(foundFolders, problems) : '';
  var listMsg = s.loading ? _dlNote('Loading…')
    : s.error ? _dlNote('Couldn’t read directory layouts: ' + s.error, '#f87171')
    : data.state !== 'read' ? _dlNote(data.words, '#fbbf24')
    : !items.length ? _dlNote(DL_NO_LAYOUTS)
    : isFolders ? (shownFolders.length || incomplete.length || leftOut ? null
        : _dlNote(!folders.length ? 'No folder follows a directory layout.' : onlyProblems && foundFolders.length ? 'No folder here has problems.' : 'No matches.'))
    : !shownLayouts.length ? _dlNote('No matches.') : null;
  function tabButton(id, label) {
    var on = view === id;
    return React.createElement('button', { key: id, 'data-dl-view-tab': id, 'aria-pressed': on, onClick: function() { setView(id); },
      style: { padding: '6px 10px', fontSize: 12, border: 'none', borderBottom: '2px solid ' + (on ? 'var(--accent)' : 'transparent'),
               background: 'transparent', color: on ? 'var(--accent)' : 'var(--muted)', cursor: 'pointer' } }, label);
  }
  return React.createElement('div', { className: 'body' },
    React.createElement('div', { className: 'sidebar', style: { width: sideW, display: 'flex', flexDirection: 'column' } },
      React.createElement('div', { style: { display: 'flex', borderBottom: '1px solid var(--border)', flexShrink: 0 } },
        tabButton('folders', 'Folders'), tabButton('layouts', 'Layouts')),
      React.createElement('div', { className: 'search-wrap', style: { display: 'flex', gap: 6 } },
        React.createElement('input', { className: 'search-input', type: 'search', value: filter,
          placeholder: isFolders ? 'Filter by folder, path or layout…' : 'Filter by layout or folder…',
          onChange: function(e) { setFilter(e.target.value); } }),
        React.createElement('button', { onClick: function() { setAttempt(attempt + 1); }, title: 'Refresh' }, '↻')),
      isFolders && React.createElement('label', { style: { fontSize: 12, padding: '2px 10px 6px', display: 'flex', gap: 6, alignItems: 'center' } },
        React.createElement('input', { type: 'checkbox', checked: onlyProblems, 'data-dl-only-problems': '',
          onChange: function(e) { setOnlyProblems(e.target.checked); } }), 'only with problems'),
      React.createElement('div', { style: { overflowY: 'auto', flex: 1, padding: listMsg ? '0 10px' : 0 } },
        listMsg,
        incomplete.concat(leftOut || []).map(function(w) {
          return React.createElement('div', { key: w, style: { padding: '0 10px' } }, _dlNote(w, '#fbbf24'));
        }),
        !isFolders && data && data.capped && _dlNote('Showing the first ' + items.length + ': the list is incomplete.', '#fbbf24'),
        isFolders ? shownFolders.map(function(f) {
            var p = dlProblemState(problems[f.guid]);
            return _dlListRow(f.guid, selected, function() { go({ folder: f.guid, name: f.displayName }); }, f.displayName,
              [f.path, dlFolderLayoutsText(f, problems[f.guid]), { text: p.words, color: p.kind === 'problems' ? '#fbbf24' : null }]);
          })
          : shownLayouts.map(function(i) {
            var names = dlFirstFolders(i);
            return _dlListRow(i.guid, selected, function() { go({ layout: i.guid }); }, i.displayName, [dlUseText(i), names && 'Folders: ' + names]);
          }),
        isFolders && !listMsg && React.createElement('div', { style: { padding: '0 10px' } }, _dlNote('A folder that follows no directory layout isn’t listed here.')))),
    React.createElement(ResizeDivider, { onMouseDown: onDivDown }),
    React.createElement('div', { className: 'main', style: { minWidth: 0, overflowY: 'auto', padding: '16px 22px' } },
      open && open.folder ? React.createElement('div', null,
          open.from && React.createElement('button', { 'data-dl-from': '', onClick: function() { go({ layout: open.from.guid }); } },
            '← ' + (open.from.name || 'Layout')),
          React.createElement(FolderLayoutCard, { key: open.folder + '-' + attempt, folderGuid: open.folder, creds: creds, onNavigate: onNavigate, resolveNav: resolveNav }))
        : open && open.layout ? React.createElement(_DlLayoutDetail, { key: open.layout, guid: open.layout, creds: creds, attempt: attempt,
          onNavigate: onNavigate, resolveNav: resolveNav,
          onOpenFolder: function(f) { go({ folder: f.guid, name: f.displayName, from: { guid: open.layout, name: openName } }); } })
        : data && data.state !== 'read' ? _dlNote(data.words, '#fbbf24')
        : _dlNote(isFolders ? 'Select a folder to see how it follows its directory layout.' : 'Select a directory layout to see it.')));
}

// On a folder's details (Data Stores).
function FolderLayoutSection({ item, creds, onNavigate, resolveNav }) {
  var types = [item.typeName].concat(item.superTypeNames || []);
  if (types.indexOf('FileFolder') === -1 && types.indexOf('DataFolder') === -1) return null;
  return React.createElement('div', null,
    React.createElement('div', { style: _DL_HDR }, 'Directory layout'),
    React.createElement(FolderLayoutCard, { key: item.guid, folderGuid: item.guid, creds: creds, embedded: true,
      onNavigate: onNavigate, resolveNav: resolveNav }));
}

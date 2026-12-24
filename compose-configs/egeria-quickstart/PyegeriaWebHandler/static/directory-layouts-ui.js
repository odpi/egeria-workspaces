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
 * Folder layout specifications (Egeria's 0583 model) have their own tab, Specifications: each layout's versions side by
 * side, each with its tree or graph, its version and the layout-standard rules bound to it. A folder under such a rule
 * is checked against the specification; its result counts every kind of violation and names each broken rule. A
 * DirectorySchemaType is then what a survey found, or a layout of the older model (the Found by surveys tab).
 * "Conforms" is said only of a check that ran and found nothing; a folder with no layout says "No layout".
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
  UNEXPECTED_DIRECTORY: 'Unexpected directory', TOO_MANY: 'Too many', MISNAMED: 'Misnamed',
  MISSING_CONTENT_FIELD: 'Missing content field', INVALID_CONTENT_VALUE: 'Invalid content value',
  UNREADABLE_CONTENT: 'Unreadable content',
  UNEXPECTED: 'Unexpected' };                                 // Resource Explorer's: it doesn't record file or folder
var DL_SIGNED_OUT = 'Couldn’t tell whether folders follow a layout: your sign-in has expired. Sign in again.';
// What to say of a read that failed: an expired sign-in in the same words everywhere, never as an empty answer.
function dlFailedText(lead, s) { return s.expired ? DL_SIGNED_OUT : lead + ': ' + s.error; }
// Why the specifications aren't known, when a list of folders would otherwise read as whole; '' when they are known.
function dlSpecsUnread(specs) {
  if (specs.loading) return '';
  if (specs.error) return dlFailedText('The folder layout specifications could not be read', specs);
  return specs.data && specs.data.state === 'not-known' ? specs.data.words : '';
}
var DL_NO_LAYOUT = 'No layout: this folder follows no layout, so it neither conforms nor fails.';
var DL_NO_FOLDERS = 'No folder follows a directory layout or a folder layout specification yet. Bind one with a ' +
  'layout-standard rule: the Dr.Egeria Publish Layout Specification command, or Publish to Egeria in Resource Explorer.';
var DL_LAYOUTS_NONE_SPECS = 'No directory layouts of the older model (DirectorySchemaType) here. Folders on this platform ' +
  'are checked against folder layout specifications: see the Layouts tab.';
var DL_NO_SPECIFICATIONS = 'No folder layout specifications are published yet. Publish one with the Dr.Egeria ' +
  'Publish Layout Specification command, or from Resource Explorer.';
var DL_FOUND_NOTE = 'Directory layouts (DirectorySchemaType): what folder surveys found, and layouts of the older model. ' +
  'On a platform with folder layout specifications, folders are checked against those (the Layouts tab).';

// "Conforms: …" only of a check that ran and found nothing; null otherwise (the headline then says the problems).
function dlVerdictText(latest) {
  if (!latest || latest.verdict !== 'conforms') return null;
  var n = latest.checkedCount, u = latest.uncheckedCount;
  return 'Conforms: no problems found' + (typeof n === 'number' ? ' in ' + n + (n === 1 ? ' check' : ' checks') : '') +
    (typeof u === 'number' && u > 0 ? ' (' + u + ' not checked)' : '') + '.';
}

// Files and folders the layout allows but does not check (Egeria's uncheckedCount: what is inside such a folder is not
// counted either). ", 32 not checked", or '' when there were none or the result doesn't say.
function dlUncheckedWords(latest) {
  var u = latest && latest.uncheckedCount;
  return typeof u === 'number' && u > 0 ? ', ' + u + ' not checked' : '';
}

// The folder page's line about them. A specification's result that has no count says so; the older model never has one.
function dlUncheckedText(latest) {
  var u = latest && latest.uncheckedCount;
  if (typeof u !== 'number') return latest && latest.layoutModel === 'specification' ? 'How much of this folder was not checked is not recorded.' : null;
  if (u <= 0) return null;
  return u + (u === 1 ? ' file or folder here was not checked: the layout allows it' : ' files and folders here were not checked: the layout allows them') +
    ' without checking. Anything inside such a folder is not counted.';
}

// A specification check's problems by kind: those found, then how many kinds had none. null for the older model.
// `latest` says whether the list is the whole total: Egeria lists at most the survey's maxPathViolations (100 by
// default), so when it lists fewer than violationCount the counts are of the first N listed, never totals, and a kind
// with none listed may still have some. "None of the kinds was found" only of a check that found none.
function dlByTypeText(byType, latest) {
  if (!byType) return null;
  var kinds = Object.keys(byType), found = kinds.filter(function(k) { return byType[k] > 0; });
  var none = kinds.length - found.length;
  var head = found.map(function(k) { return (DL_KINDS[k] || k) + ' ' + byType[k]; }).join(' · ');
  if (latest && latest.violationsComplete === false) {
    var n = latest.violationsListedCount;
    return n && found.length ? 'Of the first ' + n + ' listed: ' + head + '.' : null;
  }
  if (!found.length) return latest && latest.violationCount > 0 ? null : 'None of the ' + kinds.length + ' kinds of problem was found.';
  return head + (none ? '; none of the other ' + none + (none === 1 ? ' kind' : ' kinds') : '') + '.';
}

// When Egeria lists only some of a result's violations: what part the table shows. null when the list is the whole total
// (or nothing says it is not).
function dlListedOfText(latest) {
  if (!latest || latest.violationsComplete !== false) return null;
  var n = latest.violationsListedCount, m = latest.violationCount;
  if (!n) return "Egeria's result lists none of its " + m + ' violations (the survey was set to list none).';
  return 'Egeria lists the first ' + n + ' of ' + m + " violations (the survey's maxPathViolations is " + n +
    '); the rest are not shown here.';
}

// Resource Explorer's own checks, of folders Egeria can't survey. Always marked, so none reads as Egeria's.
var DL_RE_MARK = 'Resource Explorer’s check';
var DL_RE_NOT_EGERIA = 'Resource Explorer checked this folder itself. This is not a result of Egeria’s folder survey.';

// How much of the folder a check covered, in Resource Explorer's own words; null for the whole of it.
function dlReScopeText(c) {
  return c.wholeFolder ? null : c.scope || 'how much of the folder was checked is not recorded';
}

// What it didn't check. A missing count is not known, never 0.
function dlReUncheckedText(c) {
  var u = c.uncheckedCount;
  return typeof u !== 'number' ? 'How much of this folder was not checked is not recorded.'
    : u > 0 ? u + (u === 1 ? ' file or folder here was' : ' files and folders here were') + ' not checked.' : null;
}

var DL_RE_PUBLISH_NOTE = 'A folder checked only in Resource Explorer appears here once its result is published.';

// The folders Resource Explorer checked, as one more source of rows for the Folders tab. `s` is that read's state; null
// before it starts, when it isn't for this platform, and when it found none: then it has nothing to add.
function dlReItem(s, started) {
  if (!started) return null;
  var d = s.data || {}, item = { guid: 'resource-explorer', displayName: 'Resource Explorer’s checks', model: 'resource-explorer', folders: null };
  if (s.loading) return Object.assign(item, { useRead: null });
  if (s.error) return Object.assign(item, { useRead: false, error: s.expired ? 'your sign-in has expired' : s.error });
  if (d.state !== 'read' || !(d.folders.length || d.unplaced || d.capped)) return null;
  return Object.assign(item, { useRead: true, folders: d.folders, unplaced: d.unplaced, capped: d.capped });
}

// All of a folder's Resource Explorer checks as one count, apart from Egeria's. null when it has none.
function dlReState(checks) {
  if (!(checks || []).length) return null;
  var known = checks.filter(function(c) { return typeof c.violationCount === 'number'; });
  var n = known.reduce(function(t, c) { return t + c.violationCount; }, 0), part = checks.map(dlReScopeText).filter(function(w, i, all) { return w && all.indexOf(w) === i; });
  var sure = known.length === checks.length;
  return { count: known.length ? n : null, sure: sure && !part.length,
    words: (!known.length ? 'problems not recorded' : n ? n + (n === 1 ? ' problem' : ' problems') : 'no problems') +
      (known.length && !sure ? ' in ' + known.length + ' of ' + checks.length + ' layouts' : '') + (checks.length === 1 ? dlUncheckedWords(checks[0]) : '') +
      (part.length ? ' (' + part.join('; ') + ')' : '') };
}

// "Resource Explorer’s check. Egeria can't survey this folder": the reason as Resource Explorer wrote it.
function dlReMarkText(checks) {
  var why = (checks || []).map(function(c) { return c.cannotSurveyWords; }).filter(function(w, i, all) { return w && all.indexOf(w) === i; });
  return [DL_RE_MARK].concat(why).join(' · ');
}

// What a check says about its paths, when the table doesn't show all of them; null when it does, or when none were found.
function dlRePathsText(c) {
  if (c.violationCount === 0) return null;
  if (!c.violationsListed) return (c.violationCount === 1 ? 'The path of this problem isn’t' : 'The paths ' + (c.violationCount ? 'of these problems ' : '') + 'aren’t') +
    ' in the current result' + (c.notListedWords ? ' (' + c.notListedWords + ')' : '') + '. See ' + (c.violationCount === 1 ? 'it' : 'them') + ' in Resource Explorer.';
  var n = c.violationsListedCount, m = c.violationCount;
  if (typeof m !== 'number') return n ? null : 'No paths are listed, and how many problems there are is not recorded.';
  return n < m ? (n ? 'The first ' + n + ' of ' + m + ' problems are listed' : 'None of the ' + m + ' problems is listed') + '. See the rest in Resource Explorer.' : null;
}

// Its problems by kind, which are totals whatever is listed: "Misnamed 4 · Missing required 2."
function dlReByTypeText(c) {
  var kinds = Object.keys(c.byType || {});
  return kinds.length ? kinds.map(function(k) { return (DL_KINDS[k] || k) + ' ' + c.byType[k]; }).join(' · ') + '.' : null;
}

// "Conforms" only of a check that reached the end of the folder and found nothing.
function dlReHeadline(c) {
  return dlVerdictText(c) || (c.wholeFolder ? '' : 'Of what was checked: ') + dlHeadline(c) + '.';
}

// Which model a folder's layout is: a folder layout specification (with its version) or the older directory layout.
function dlModelText(section) {
  if (!section) return '';
  if (section.model === 'specification')
    return 'Folder layout specification' + (section.version ? ', version ' + section.version : '');
  return 'Directory layout (the older model)';
}

// A specification's tree as rows to draw, top folder first: {id, depth, name, kinds, repeat, tokens, contentFields, role, fold}.
// What says nothing new is folded: a folder whose contents were already shown under another one, and the names a folder
// allows without checking, when there are several. `fold` is null, or {open, kind: 'folder' | 'same' | 'unchecked', count
// (the rows it stands for), as (the folder with the same contents)}. `flipped` is {row id: true} for each fold the reader
// changed from how it starts; with `closed`, every fold starts closed.
function dlSpecTreeRows(tree, flipped, closed) {
  var out = [], ids = {}, next = 0, shown = {};
  function sign(node) {                                     // equal numbers: the same contents, to any depth
    if (node._in === undefined) {
      node._rows = 0;
      var key = JSON.stringify((node.children || []).map(function(k) {
        sign(k); node._rows += 1 + k._rows;
        return [k.namePattern, k.kinds, !!k.repeat, k.tokens, k.contentFields, k.words, k.role, k._in];
      }));
      node._in = ids[key] || (ids[key] = ++next);
    }
    return node._in;
  }
  function isOpen(id, start) { return (flipped || {})[id] ? !start : start; }
  function row(k, id, depth, fold) {
    out.push({ id: id, depth: depth, name: k.namePattern, kinds: k.words || (k.kinds || []).join(' + ') || 'placed', repeat: !!k.repeat, role: k.role || '',
      tokens: (k.tokens || []).map(function(t) { return t.position + ': ' + t.name; }).join(', '),
      contentFields: (k.contentFields || []).length, fold: fold });
  }
  function walk(node, above, depth) {
    var kids = node.children || [];
    var quiet = kids.filter(function(k) { return (k.kinds || []).join() === 'unchecked' && !(k.children || []).length && !k.repeat; });
    if (quiet.length < 2) quiet = [];
    kids.forEach(function(k, i) {
      if (quiet.indexOf(k) >= 0) return;
      var id = above + '/' + i, fold = null;
      if ((k.children || []).length) {
        var as = k._rows > 1 ? shown[k._in] : undefined;
        if (as === undefined) shown[k._in] = k.namePattern;
        fold = { open: isOpen(id, !closed && as === undefined), kind: as === undefined ? 'folder' : 'same', count: k._rows, as: as };
      }
      row(k, id, depth, fold);
      if (fold && fold.open) walk(k, id, depth + 1);
    });
    if (quiet.length) {
      var qid = above + '/unchecked', open = isOpen(qid, false);
      out.push({ id: qid, depth: depth, name: '', kinds: 'unchecked', repeat: false, role: '', tokens: '', contentFields: 0,
        fold: { open: open, kind: 'unchecked', count: quiet.length } });
      if (open) quiet.forEach(function(k, i) { row(k, qid + '/' + i, depth + 1, null); });
    }
  }
  sign(tree || {});
  walk(tree || {}, '', 0);
  return out;
}

// What a closed fold says it stands for.
function dlSpecFoldText(fold) {
  if (!fold) return '';
  if (fold.kind === 'unchecked') return fold.count + ' names allowed here and not checked';
  if (fold.kind === 'same') return '(the same contents as ' + fold.as + ' above)';
  return fold.open ? '' : '(' + fold.count + (fold.count === 1 ? ' row' : ' rows') + ' folded)';
}

// One line of a layout as Egeria records it with a result (FolderLayoutSpecification.toTemplate, and the older
// DirectoryLayout's): a path of name patterns, where a folder ends in "/", then its flags in brackets. The patterns hold
// brackets, braces and "/" of their own, so flags are read from the end, and a "/" inside braces doesn't split.
// {names, kinds, words, role}, or null when the line can't be read.
function dlCheckedLine(line) {
  var flags = [], path = line, m;
  while ((m = /^(.*\S) \[([^\[\]]+)\]$/.exec(path))) { flags.unshift(m[2]); path = m[1]; }
  var names = [], cur = '', depth = 0, outside = '';
  for (var i = 0; i < path.length; i++) {
    var c = path[i];
    if (c === '{') depth++;
    if (!depth) outside += c;
    if (c === '}' && --depth < 0) return null;
    cur += c;
    if (c === '/' && !depth) { if (cur === '/') return null; names.push(cur); cur = ''; }
  }
  if (cur) names.push(cur);
  if (depth || !names.length || / \[(optional|multiple|required|unchecked|role=|for each |when )/.test(outside)) return null;
  var kind = 'required', many = '', each = '', there = [], role = '', other = [];
  flags.forEach(function(f) {
    if (f === 'optional') kind = 'allowed';
    else if (f === 'unchecked') kind = 'unchecked';
    else if (f === 'multiple') many = ', may be more than one';
    else if (f.indexOf('for each ') === 0) each = ' for each ' + f.slice(9).split(', ').join(' and ');
    else if (f.indexOf('when present ') === 0) there.push(f.slice(13));
    // Egeria applies it only where none of these names is there.
    else if (f.indexOf('when absent ') === 0) there = there.concat(f.slice(12).split(', ').map(function(n) { return 'no ' + n; }));
    else if (f.indexOf('role=') === 0) role = f.slice(5);
    else if (f !== 'required') other.push(' [' + f + ']');
  });
  return { names: names, kinds: [kind], role: role,
    words: kind + each + (there.length ? ' if there is ' + there.join(' and ') : '') + many + other.join('') };
}

// The recorded text as a tree for dlSpecTreeRows, a row for each line, or null when any line can't be read or placed:
// the caller then shows the text, so no line is lost.
function dlCheckedTree(text) {
  var tree = { children: [] }, at = [tree];                 // at[n]: the folder that lines of n + 1 names are in
  var lines = String(text || '').split(/\r?\n/).filter(function(l) { return l.trim(); });
  for (var i = 0; i < lines.length; i++) {
    var r = dlCheckedLine(lines[i]);
    if (!r || r.names.length > at.length) return null;
    var last = r.names.length - 1;
    for (var n = 0; n < last; n++) if (at[n + 1].namePattern !== r.names[n]) return null;
    var node = { namePattern: r.names[last], kinds: r.kinds, words: r.words, role: r.role, children: [] };
    at[last].children.push(node);
    at = at.slice(0, last + 1);
    if (/\/$/.test(node.namePattern)) at.push(node);
  }
  return lines.length ? tree : null;
}

// A layout's description to read: {text, more, left}. pyegeria writes what it could not carry from a layout profile as one
// sentence, "Not carried: <item> (gap <n>: <why>); …": `left` is that as [{why, items}], each reason once, without the gap
// numbers. Any other long description is cut, with all of it in `more`. Nothing is dropped: text of another form stays.
function dlDescription(description) {
  var all = String(description || '').trim(), at = all.indexOf(' Not carried: ');
  if (at > 0) {
    var rest = all.slice(at + 14), re = /(.+?) \(gap (\d+): (.+?)\)(; |\.$)/g, by = {}, left = [], read = 0, m;
    while ((m = re.exec(rest)) && m.index === read) {
      read = re.lastIndex;
      if (!by[m[3]]) left.push(by[m[3]] = { why: m[3], items: [] });
      by[m[3]].items.push(m[1]);
    }
    if (read === rest.length) return { text: all.slice(0, at), more: null, left: left };
  }
  if (all.length <= 280) return { text: all, more: null, left: [] };
  return { text: all.slice(0, 240).replace(/\s+\S*$/, '') + '…', more: all, left: [] };
}

// Which of all the layouts are published, in the shape of the older /layout-specifications answer, from /layouts' read. The
// lists of folders go by this: a layout that is only in a file has no folders in Egeria.
function dlPublishedOf(all) {
  if (!all.data) return { loading: all.loading, error: all.error, expired: all.expired, data: null };
  var p = all.data.published;
  if (p.state === 'failed') return { loading: false, error: p.words, data: null };
  return { loading: false, error: '', data: { state: p.state, words: p.words, capped: p.capped,
    layouts: all.data.layouts.filter(function(l) { return l.versions.length > 0; }) } };
}

function dlChecksText(l) {
  return l.checks === true ? 'Checks folders' : l.checks === false ? 'Only recognises folders'
    : 'Whether it checks folders isn’t known';
}

function dlSourceText(l) {
  if (!l.source) return '';                                   // an older pyegeria, which can't say
  if (l.source === 'published') return 'Only in Egeria';
  return 'Comes with pyegeria' + (l.version ? ', version ' + l.version : '');
}

// Whether a layout is published here. `known` is false when Egeria's list couldn't be read: that is not "not published".
function dlPublishedText(l, known) {
  if (l.versions.length) return 'Published: ' + l.versions.map(function(v) { return v.version || 'version not recorded'; }).join(', ');
  return known ? 'Not published here' : 'Whether it’s published isn’t known';
}

// What to say on the page of a layout with no published version.
function dlUnpublishedNote(l, known) {
  if (l.error) return 'This layout’s file can’t be read, so it can’t be used: ' + l.error;
  if (!known) return 'Egeria’s list of layouts couldn’t be read, so whether this one is published isn’t known.';
  if (l.checks === false) return 'It says what a folder is, and has no rules a folder can break. So there is nothing to publish.';
  return 'It isn’t published in this Egeria, or you may not see it there. Resource Explorer can check a folder against it and ' +
    'publish it. So can the Dr.Egeria Publish Layout Specification command.';
}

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
  if (f.status === 'no-layout') return ['No layout', '—'];
  if (f.status === 'not-checked') return [DL_NOT_CHECKED, '—'];
  if (f.status === 'unreadable') return ['A result could not be read', 'Not known'];
  if (f.status === 'order-not-known') return ['Latest result not known', 'Not known'];
  var score = typeof f.score === 'number' ? f.score + '%' : 'Score not recorded';
  var count = typeof f.violationCount === 'number' ? String(f.violationCount) : 'Not recorded';
  return [score, count + dlUncheckedWords(f) + ' (' + dlDate(f.lastConfirmed) + ')'];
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

// How problems against one of a folder's layouts are treated: the mode its latest check recorded, else its rule's own now;
// '' when neither says. `section` is one of the folder answer's `layouts`.
function dlSectionMode(section) {
  var latest = ((section && section.findings) || {}).latest, rule = (section || {}).rule;
  return (latest && latest.enforcementMode) || (rule && rule.enforcementMode) || '';
}

// What the rule means for someone reading the result. `mode` is dlSectionMode's.
function dlModeSentence(mode, hasRule) {
  if (mode === 'advisory') return 'Advisory: problems are reported, and nobody is asked to act.';
  if (mode === 'enforced') return 'Enforced: each problem also becomes a request for action.';
  if (!hasRule && !mode) return 'No rule applies this layout: problems are reported, and nobody is asked to act.';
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

// ── The Folders view, from each layout's use (names, and the folders each is inside) and each folder's own result (problems).
// One row per folder, with every layout it has.
function dlFolderRows(layouts) {
  var by = {}, rows = [];
  (layouts || []).forEach(function(l) {
    (l.folders || []).forEach(function(f) {
      if (!by[f.guid]) {
        by[f.guid] = { guid: f.guid, displayName: f.displayName, path: f.path || '', parents: f.parents || [], parentsRead: f.parentsRead !== false, applied: [], checks: [] };
        rows.push(by[f.guid]);
      }
      if (l.model === 'resource-explorer') by[f.guid].checks = f.checks;
      else by[f.guid].applied.push({ guid: l.guid, displayName: l.displayName });
    });
  });
  return rows.sort(function(a, b) { return a.displayName.toLowerCase() < b.displayName.toLowerCase() ? -1 : 1; });
}

// The rows as a tree, in the order shown: [{row, depth, between, above, below, byPath}]. A row is under the nearest folder
// above it that is also a row, by Egeria's own links, because those are what a folder survey follows; `between` names the
// folders in the middle that follow no layout. `above` and `below` are the rows above it (nearest first) and every row
// under it, each once. A loop of links ends at its first folder. `byPath` is the folder it is inside by path alone.
function dlFolderTree(rows) {
  var by = {}, parent = {}, between = {}, kids = {}, out = [];
  rows.forEach(function(r) { by[r.guid] = r; });
  rows.forEach(function(r) {
    var names = [];
    for (var i = 0; i < r.parents.length; i++) {
      var p = r.parents[i];
      if (!by[p.guid]) { names.unshift(p.displayName); continue; }
      for (var up = p.guid; up && up !== r.guid; up = parent[up]);
      if (!up) { parent[r.guid] = p.guid; between[r.guid] = names; }
      break;
    }
  });
  rows.forEach(function(r) { var k = parent[r.guid] || ''; (kids[k] = kids[k] || []).push(r); });
  (function walk(key, depth, above) {
    (kids[key] || []).slice().sort(function(a, b) {                 // stable: those with the same folders between stay together
      var x = (between[a.guid] || []).join('/'), y = (between[b.guid] || []).join('/');
      return x < y ? -1 : x > y ? 1 : 0;
    }).forEach(function(r) {
      var node = { row: r, depth: depth, between: between[r.guid] || [], above: above, below: [], byPath: null };
      above.forEach(function(a) { a.below.push(r); });
      out.push(node);
      walk(r.guid, depth + 1, [node].concat(above));
    });
  })('', 0, []);
  out.forEach(function(n) {
    var best = null;
    rows.forEach(function(r) {
      var base = r.path.replace(/\/+$/, '');
      if (r !== n.row && base && n.row.path.indexOf(base + '/') === 0 && n.row.path.length > base.length + 1 &&
          (!best || r.path.length > best.path.length)) best = r;
    });
    if (best && n.row.parentsRead && !n.row.parents.some(function(p) { return p.guid === best.guid; })) n.byPath = best;
    n.above = n.above.map(function(a) { return a.row; });
  });
  return out;
}

// The same words whether the link is missing or is one the viewer isn't shown: the page can't tell, and doesn't hint.
function dlByPathText(node) {
  return node.byPath ? 'inside ' + node.byPath.displayName + ' by its path, but Egeria shows no link between them, so a survey of ' +
    node.byPath.displayName + ' may not check this one' : '';
}

// The folder's layouts. A layout's mode is from the folder's own answer, so it is left out until that is read: a layout may
// have several rules, each with its own mode, and one linked directly has none.
function dlFolderLayoutsText(row, answer) {
  var read = (answer && answer.state === 'read' && answer.layouts) || [];
  return row.applied.map(function(l) {
    var modes = read.filter(function(x) { return x.guid === l.guid; }).map(function(x) {
      return dlSectionMode(x) || (x.rule ? 'enforcement mode not recorded' : 'no rule');
    }).filter(function(m, i, all) { return all.indexOf(m) === i; });
    return modes.length ? l.displayName + ' · ' + modes.join(' and ') : l.displayName;
  }).concat((row.checks || []).map(function(c) { return c.displayName; })).join(' · ');
}

function dlMatches(q, texts) {
  return !q || texts.some(function(t) { return String(t || '').toLowerCase().indexOf(q) !== -1; });
}

// One layout's problem count in a folder. Never "0" for something not measured.
function dlSectionState(section) {
  var f = (section && section.findings) || {}, n = f.latest && f.latest.violationCount;
  if (f.status === 'not-checked') return { count: null, words: 'not yet checked' };
  if (f.status !== 'checked') return { count: null, words: 'latest result not known' };
  return typeof n === 'number' ? { count: n, unchecked: f.latest.uncheckedCount > 0 ? f.latest.uncheckedCount : 0,
    words: n + (n === 1 ? ' problem' : ' problems') + dlUncheckedWords(f.latest) } : { count: null, words: 'problems not recorded' };
}

// A folder's sections by layout: [[section, ...], ...]. Two rules may use one layout, each with a section.
function dlByLayout(sections) {
  var by = {}, out = [];
  (sections || []).forEach(function(x) {
    if (!by[x.guid]) out.push(by[x.guid] = []);
    by[x.guid].push(x);
  });
  return out;
}

// A folder's problem count, from its own result: undefined while it is being read. With several layouts it is all of their
// problems, and says when some of them have no count. Resource Explorer's own result is said apart (`re`) and never added
// to Egeria's count; on a folder Egeria has no layout for, it is the row's result, so the row reads and filters as any other. A layout used by two rules counts once, as it was last checked.
// What was not checked is said with it. Each layout has its own number of those, never added up: they may be the same files.
function dlProblemState(r) {
  if (r === undefined) return { kind: 'counting', count: null, partial: false, words: 'counting…' };
  if (r && (r.state === 'not-known' || r.couldntTell && !r.layouts.length && !(r.resourceExplorerChecks || []).length))
    return { kind: 'unknown', count: null, partial: false, words: 'couldn’t tell' };
  if (!r || r.state !== 'read') return { kind: 'unknown', count: null, partial: false, words: 'problems not read' };
  var re = dlReState(r.resourceExplorerChecks), of = 'Resource Explorer’s check: ';
  if (re) {
    var own = r.layouts.length ? dlProblemState(Object.assign({}, r, { resourceExplorerChecks: [] })) : null;
    var reKind = re.count ? 'problems' : re.sure ? 'none' : 'unknown';
    return own ? Object.assign(own, { re: re, words: own.words + '; ' + of + re.words, kind: own.kind === 'problems' || reKind === 'problems' ? 'problems'
        : own.kind === 'none' && reKind === 'none' ? 'none' : 'unknown' })
      : { kind: reKind, count: null, partial: false, re: re, reOnly: true, words: of + re.words };
  }
  var when = function(x) { return Date.parse((x.findings.latest || {}).lastConfirmed) || 0; };
  var all = dlByLayout(r.layouts).map(function(same) {
    var counted = same.filter(function(x) { return dlSectionState(x).count !== null; }).sort(function(a, b) { return when(b) - when(a); });
    return dlSectionState(counted[0] || same[0]);
  }), known = all.filter(function(x) { return x.count !== null; });
  if (!known.length) return { kind: 'unknown', count: null, partial: false, words: (all[0] || { words: 'not yet checked' }).words };
  var n = known.reduce(function(t, x) { return t + x.count; }, 0), missing = all.length - known.length;
  var not = known.map(function(x) { return x.unchecked; }).filter(Boolean);
  var words = (n ? n + (n === 1 ? ' problem' : ' problems') : 'no problems') +
    (not.length ? ', ' + not.join(' and ') + ' not checked' + (all.length > 1 ? ',' : '') : '') +
    (missing ? ' in ' + known.length + ' of ' + all.length + ' layouts; ' + (missing === 1 ? 'the other has' : 'the others have') + ' no count'
      : all.length > 1 ? ' in ' + all.length + ' layouts' : '');
  return { kind: n ? 'problems' : missing ? 'unknown' : 'none', count: n, partial: missing > 0, unchecked: not.length > 0, words: words };
}

// The problems of the folders under one, apart from its own: each folder once. null when there are none under it.
// `reading`: some layouts' folders are still being read, so more may appear.
function dlBelowState(below, results, reading) {
  if (!below.length) return null;
  var n = 0, counting = 0, unknown = 0, unchecked = 0, re = 0;
  below.forEach(function(r) {
    var p = dlProblemState(results[r.guid]);
    n += p.count || 0;
    re += p.re ? p.re.count || 0 : 0;
    if (p.unchecked) unchecked++;
    if (p.kind === 'counting') counting++; else if (p.reOnly ? !p.re.sure : p.count === null || p.partial) unknown++;
  });
  var out = [];
  if (n) out.push(n + ' in folders inside it'); else if (!counting && !unknown && !reading && !re) out.push('none in folders inside it');
  if (re) out.push(re + ' by Resource Explorer’s check in folders inside it');
  if (counting || reading) out.push(out.length ? 'still counting' : 'counting the folders inside it…');
  if (unknown) out.push(unknown + (unknown === 1 ? ' folder' : ' folders') + ' inside it with no full count');
  if (unchecked) out.push(unchecked + (unchecked === 1 ? ' folder' : ' folders') + ' inside it not fully checked');
  return { count: n, re: re, counting: !!(counting || reading), unknown: unknown, words: out.join(', ') };
}

// A row's own problems and those of the folders inside it, so neither reads as part of the other:
// "none here, 3 in folders inside it".
function dlRowProblemsText(own, below) {
  if (!below) return own.words;
  if (own.count === null || own.re) return own.words + '; ' + below.words;
  if (own.unchecked) return own.words + ' here; ' + (below.count ? 'problems: ' : '') + below.words;
  return (own.count === 0 && !own.partial && below.count ? 'none' : own.words) + ' here, ' + below.words;
}

// The nodes of the tree to show, each with `dim` when it is there only to show where another one is. Without a filter, all.
function dlShownNodes(tree, q, onlyProblems, results) {
  var keep = {}, hit = {};
  tree.forEach(function(n) {
    hit[n.row.guid] = dlMatches(q, [n.row.displayName, n.row.path].concat(n.row.applied.concat(n.row.checks || []).map(function(l) { return l.displayName; }),
      (n.row.checks || []).length ? [dlReMarkText(n.row.checks)] : []));
    if (!hit[n.row.guid] || (onlyProblems && dlProblemState(results[n.row.guid]).kind !== 'problems')) return;
    keep[n.row.guid] = true;
    n.above.forEach(function(a) { keep[a.guid] = true; });
  });
  return tree.filter(function(n) { return keep[n.row.guid]; }).map(function(n) { return Object.assign({}, n, { dim: !hit[n.row.guid] }); });
}

// Leaves out what is under a closed row.
function dlOpenNodes(nodes, closed) {
  return nodes.filter(function(n) { return !n.above.some(function(a) { return closed[a.guid]; }); });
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
function dlFoldersIncomplete(sources, capped) {
  var own = sources.filter(function(l) { return l.model === 'resource-explorer'; })[0];
  var layouts = sources.filter(function(l) { return l !== own; });
  var reading = layouts.filter(function(l) { return l.useRead === null; }).length;
  var failed = layouts.filter(function(l) { return l.useRead === false; }).map(function(l) { return l.displayName; });
  var out = [];
  if (reading) out.push('Still reading the folders of ' + reading + (reading === 1 ? ' layout…' : ' layouts…'));
  if (failed.length) out.push('This list is incomplete: the folders of ' + failed.join(', ') + ' could not be read.');
  if (own && own.useRead === null) out.push('Still loading the folders Resource Explorer checked…');
  if (own && own.useRead === false) out.push('This list is incomplete: the folders Resource Explorer checked could not be read (' + own.error + ').');
  if (own && own.capped) out.push('This list is incomplete: only some of the folders Resource Explorer checked were read.');
  if (own && own.unplaced) out.push(own.unplaced + (own.unplaced === 1 ? ' result' : ' results') + ' of Resource Explorer came with no folder, so ' +
    (own.unplaced === 1 ? 'it isn’t' : 'they aren’t') + ' listed.');
  var lost = dlFolderRows(sources).filter(function(r) { return !r.parentsRead; }).map(function(r) { return r.displayName; });
  if (lost.length) out.push('What these are inside could not be read, so they may be in the wrong place: ' + lost.join(', ') + '.');
  if (capped) out.push('This list is incomplete: only the first ' + layouts.length + ' layouts were read.');
  return out;
}

// A specification version as a layout of the Folders tab: its name and the use read for it (null: still being read).
function dlSpecItems(specLayouts, uses) {
  var out = [];
  (specLayouts || []).forEach(function(l) {
    (l.versions || []).forEach(function(v) {
      var item = { guid: v.guid, displayName: v.displayName || (l.layout + (v.version ? ' ' + v.version : '')),
                   model: 'specification', useRead: null, folders: null };
      out.push(uses && uses[v.guid] ? Object.assign(item, uses[v.guid], { guid: v.guid, displayName: item.displayName }) : item);
    });
  });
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

// What an address asks this tab to open when the page loads, or null: ?view=layouts#data-assets is the list of layouts, and
// &layout=<name>&version=<version> opens one of them. Other apps link to this.
function dlLayoutsNavTarget(search, hash) {
  var p = new URLSearchParams(search || '');
  if (String(hash || '').replace(/^#/, '') !== 'data-assets' || p.get('guid') || p.get('view') !== 'layouts') return null;
  return { section: 'data-assets', tab: 'directory-layouts', layouts: { layout: p.get('layout') || '', version: p.get('version') || '' } };
}

// The address of what is open: a folder's result here (`view` tells it from the folder's own page), a layout of the list
// (`spec`), the list itself (`all`), or a layout that a survey found.
function dlLinkTo(pathname, open) {
  if (open && (open.spec || open.all)) return pathname + '?view=layouts' + (open.spec ? '&layout=' + encodeURIComponent(open.spec) : '') +
    (open.spec && open.version ? '&version=' + encodeURIComponent(open.version) : '') + '#data-assets';
  if (!open || !(open.folder || open.layout)) return pathname + '#data-assets';
  return pathname + '?guid=' + encodeURIComponent(open.folder || open.layout) + (open.folder ? '&view=folder-layout' : '') + '#data-assets';
}

function dlDatesText(x) {
  return 'Found ' + dlDate(x.found) + (dlDate(x.found) === dlDate(x.lastConfirmed) ? '' : ', last confirmed ' + dlDate(x.lastConfirmed)) +
    ', by ' + (x.producer || 'engine not known') + '.';
}

// "Checked 2026-12-17 10:00 UTC in the survey of …": a folder is also checked by a survey of a folder above it. Says nothing
// about whose survey it was when that isn't known, or is a folder the viewer isn't shown. Egeria keeps one result while it
// stays the same, so when it was first found is added only when that was another time.
function dlCheckedText(latest) {
  var of = latest.surveyOf;
  var when = dlDate(latest.lastConfirmed), first = latest.found ? dlDate(latest.found) : when;
  return 'Checked ' + when + (!of ? '' : of.own ? ' in a survey of this folder' : ' in the survey of ' + of.displayName) +
    ', by ' + (latest.producer || 'engine not known') + '.' + (first === when ? '' : ' First found ' + first + '.');
}

// For a layout the latest survey of the folder didn't check: never "0 problems".
function dlNotCheckedByText(section) {
  var by = section.notCheckedBy;
  if (!by) return '';
  return 'Not checked by the latest survey (' + dlDate(by.date) + '), which checked ' + by.layout + '.' +
    (section.findings.latest ? ' The result below is from an earlier one.' : '');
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
    parts.push({ key: 'conforming', filter: 'conforming', count: t.conforming, words: n(t.conforming, 'conforms', 'conform') +
      (t.conformingPartly ? ' (' + t.conformingPartly + ' not fully checked)' : '') });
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

// A read refused because the sign-in expired (egeriaFetch has already tried to renew it) is asked again when the page is
// looked at again, as after signing in on another tab. Signing in on this page changes creds, which reads again too.
function _useDlJson(url, creds, attempt) {
  var _s = React.useState({ loading: true, data: null, error: '' }), s = _s[0], set = _s[1];
  var _b = React.useState(0), back = _b[0], setBack = _b[1];
  var signedOut = !!s.expired;
  React.useEffect(function() {
    if (!signedOut) return undefined;
    var again = function() { if (document.visibilityState !== 'hidden') setBack(function(n) { return n + 1; }); };
    window.addEventListener('focus', again);
    document.addEventListener('visibilitychange', again);
    return function() { window.removeEventListener('focus', again); document.removeEventListener('visibilitychange', again); };
  }, [signedOut]);
  React.useEffect(function() {
    // creds is null until a persona is chosen or Connect is used: egeriaFetch then lets the server use its
    // defaults, as the other Catalog views do. Waiting for creds here left "Loading…" on screen for good.
    var cancelled = false;
    set({ loading: true, data: null, error: '' });
    if (!url) return undefined;                                  // not to be read yet
    _dlFetch(url, creds)
      .then(function(d) { if (!cancelled) set({ loading: false, data: d, error: '' }); })
      .catch(function(e) { if (!cancelled) set({ loading: false, data: null, error: e.message, expired: e.status === 401 && !!creds }); });
    return function() { cancelled = true; };
  }, [url, creds, attempt, back]);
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
      React.createElement('span', null, _dlExpected(v.expectedPattern),
        v.ruleId && React.createElement('div', { 'data-dl-rule-id': v.ruleId, style: { fontSize: 11, color: 'var(--dim)' } }, 'Rule ' + v.ruleId)),
    ].concat(acted ? [v.action ? _dlBadge((openRow === key ? '▾ ' : '▸ ') + 'action requested', '#fbbf24') : ''] : []) });
    if (v.action && openRow === key) out.push({ key: key + '-a', cells: [
      v.action.summary, v.action.actionRequested, 'Rule: ' + (dlNameOf(v.action.ruleViolated, ruleNames) || 'not recorded'),
      'Raised by ' + (v.action.producer || 'not recorded') + (v.action.offendingPath ? ' on ' + v.action.offendingPath : ''),
    ] });
  });
  return acted ? _dlTable(['Path', 'Kind', 'Allowed here', 'Action'], ['30%', '16%', '36%', '18%'], out)
    : _dlTable(['Path', 'Kind', 'Allowed here'], ['38%', '18%', '44%'], out);
}

// A plain button in the page's own colours: without them the browser draws it white on the dark page.
var _DL_BTN = { fontSize: 11, padding: '3px 8px', borderRadius: 4, border: '1px solid var(--border)', background: 'var(--card)',
  color: 'var(--text)', cursor: 'pointer' };

// Copies the address of a folder's result, and says whether it worked.
function _DlCopyLink({ open }) {
  var _c = React.useState(''), said = _c[0], setSaid = _c[1];
  return React.createElement('button', { 'data-dl-copy-link': '', title: open.spec ? 'Copy a link that opens this layout' : 'Copy a link that opens this result',
    onClick: function() {
      copyToClipboard(window.location.origin + dlLinkTo(window.location.pathname, open))
        .then(function(ok) { setSaid(ok ? 'Link copied' : 'Couldn’t copy the link'); setTimeout(function() { setSaid(''); }, 2500); });
    }, style: _DL_BTN }, said || 'Copy link');
}

function _dlPre(text) { return React.createElement('pre', { style: { fontSize: 11, whiteSpace: 'pre-wrap' } }, text); }

// A layout's or a version's description (dlDescription), with the long part folded.
function _dlDescribed(description, color) {
  var d = dlDescription(description);
  if (!d.text) return null;
  var count = d.left.reduce(function(n, g) { return n + g.items.length; }, 0);
  var summary = { style: { fontSize: 12, cursor: 'pointer' } };
  return React.createElement('div', { 'data-dl-description': '' }, _dlNote(d.text, color),
    count > 0 && React.createElement('details', { 'data-dl-left-out': count },
      React.createElement('summary', summary, 'What the profile has and this layout leaves out (' + count + ')'),
      d.left.map(function(g) {
        return React.createElement('div', { key: g.why, style: { fontSize: 12, margin: '6px 0 0 14px' } },
          React.createElement('div', { style: { color: 'var(--dim)' } }, g.why.charAt(0).toUpperCase() + g.why.slice(1) + ':'),
          React.createElement('ul', { style: { margin: '2px 0 0 16px', padding: 0 } },
            g.items.map(function(x, i) { return React.createElement('li', { key: i }, x); })));
      })),
    d.more && React.createElement('details', null, React.createElement('summary', summary, 'All of the description'), _dlNote(d.more, color)));
}

// Results against layouts the folder no longer has.
function _dlEarlierLayouts(list) {
  return React.createElement('div', null, _dlNote('Results against layouts this folder no longer follows'),
    _dlTable(['Layout', 'Score', 'Violations', 'Last confirmed'], ['34%', '16%', '16%', '34%'], list.map(function(v, i) {
      return { key: i, cells: [v.layoutStandard, typeof v.score === 'number' ? v.score + '%' : 'not recorded',
        typeof v.violationCount === 'number' ? v.violationCount : 'not recorded', dlDate(v.lastConfirmed)] };
    })));
}

function _dlFold(open, toggle, title, body) {
  return React.createElement('div', null,
    React.createElement('button', { 'aria-expanded': open, onClick: toggle, style: Object.assign({}, _DL_HDR, { cursor: 'pointer', display: 'block',
      width: '100%', textAlign: 'left', background: 'transparent', border: 'none', borderBottom: _DL_HDR.borderBottom }) }, (open ? '▾ ' : '▸ ') + title),
    open && body);
}

// A row's name in a layout tree, with the button that opens or closes what is folded there.
function _dlSpecNameCell(r, flip) {
  var words = dlSpecFoldText(r.fold);
  return React.createElement('div', { title: r.name ? dlPatternMeaning(r.name) : undefined, style: { paddingLeft: r.depth * 16 } },
    r.fold && React.createElement('button', { 'data-dl-spec-fold': r.fold.kind, 'aria-expanded': r.fold.open,
      'aria-label': (r.fold.open ? 'Close ' : 'Open ') + (r.name || words), onClick: function() { flip(r.id); },
      style: { border: 'none', background: 'transparent', color: 'inherit', padding: '0 6px 0 0', cursor: 'pointer', font: 'inherit' } }, r.fold.open ? '▾' : '▸'),
    r.name && React.createElement('code', null, r.name), r.repeat ? ' (shown above)' : '',
    words && React.createElement('span', { style: { color: 'var(--dim)' } }, (r.name ? ' ' : '') + words));
}

function _dlFlip(set) {
  return function(id) { set(function(m) { var n = Object.assign({}, m); if (n[id]) delete n[id]; else n[id] = true; return n; }); };
}

// The layout a result was checked against, from the text recorded with it: the specification may have changed since.
// The text can be thousands of lines, so it is read when this is opened, once.
function _DlCheckedLayout({ text }) {
  var _r = React.useState(null), read = _r[0], setRead = _r[1];
  var _f = React.useState({}), flipped = _f[0], setFlipped = _f[1];
  var _t = React.useState(false), asText = _t[0], setAsText = _t[1];
  var open = !!read && read.text === text, tree = open ? read.tree : null;
  var rows = tree && !asText ? dlSpecTreeRows(tree, flipped, true) : [];
  var roles = !!tree && / \[role=/.test(text);
  function toggle() { setFlipped({}); setRead(open ? null : { text: text, tree: dlCheckedTree(text) }); }
  return React.createElement('div', { 'data-dl-checked-layout': '' },
    React.createElement('button', { 'aria-expanded': open, onClick: toggle,
      style: { border: 'none', background: 'transparent', color: 'inherit', padding: '4px 0', cursor: 'pointer', fontSize: 12 } },
      (open ? '▾ ' : '▸ ') + 'Layout checked'),
    tree && React.createElement('div', null,
      React.createElement('button', { onClick: function() { setAsText(!asText); }, style: _DL_BTN }, asText ? 'Show as a tree' : 'Show as text')),
    open && !tree && _dlNote('This layout can’t be shown as a tree, so here is the text recorded with the result.', '#fbbf24'),
    open && (asText || !tree) ? _dlPre(text)
      : rows.length > 0 && _dlTable(['Name pattern', 'Rule'].concat(roles ? ['Role'] : []), roles ? ['52%', '30%', '18%'] : ['62%', '38%'],
          rows.map(function(r) { return { key: r.id, cells: [_dlSpecNameCell(r, _dlFlip(setFlipped)), r.kinds].concat(roles ? [r.role] : []) }; })));
}

// How a folder follows one of its layouts. `titled`: one of several, so each starts with this title. `children` (for a
// folder with one layout) go between its result and its history; `earlier` are results against layouts it no longer has.
function _DlLayoutResult({ section, titled, nav, children, earlier }) {
  var _o = React.useState(''), openRow = _o[0], setOpenRow = _o[1];
  var _h = React.useState(false), showHistory = _h[0], setShowHistory = _h[1];
  var f = section.findings, latest = f.latest, rule = section.rule;
  var name = section.displayName || section.qualifiedName;
  var status = dlFindingsStatusText(f.status), notBy = dlNotCheckedByText(section);
  return React.createElement('div', { 'data-dl-section': section.guid, style: titled ? { marginBottom: 22 } : undefined },
    titled && React.createElement('div', { style: { fontSize: 14, fontWeight: 700, marginTop: 14, display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' } },
      titled, _dlBadge(dlSectionState(section).words, dlSectionState(section).count ? '#fbbf24' : null),
      _dlViewButton({ guid: section.guid, typeName: section.typeName || 'DirectorySchemaType', displayName: name }, nav)),
    React.createElement('div', { 'data-dl-follows': '', style: { padding: '6px 0', fontSize: 12 } },
      'Follows ', React.createElement('strong', null, name), '. ' + dlModeSentence(dlSectionMode(section), !!rule),
      React.createElement('div', { 'data-dl-model': section.model || '', style: { color: 'var(--dim)', fontSize: 11, marginTop: 2 } },
        dlModelText(section) + ' · linked ' + (section.via === 'Schema' ? 'directly (Schema)' : 'through the rule (GovernedBy)') +
        (rule ? ' · rule ' + (rule.displayName || rule.qualifiedName) : '') +
        (rule && latest && latest.enforcementMode && rule.enforcementMode && rule.enforcementMode !== latest.enforcementMode
          ? ' · the rule is now ' + rule.enforcementMode : ''))),
    status && !(notBy && f.status === 'not-checked') && _dlNote(status, '#fbbf24'),
    notBy && _dlNote(notBy, '#fbbf24'),
    latest && React.createElement('div', null,
      React.createElement('div', { style: _DL_HDR }, 'Latest conformance'),
      dlVerdictText(latest) ? React.createElement('div', { 'data-dl-verdict': 'conforms' }, _dlNote(dlVerdictText(latest), 'var(--text)'))
        : _dlNote(dlHeadline(latest), 'var(--text)'),
      dlUncheckedText(latest) && React.createElement('div', { 'data-dl-unchecked': '' }, _dlNote(dlUncheckedText(latest), '#fbbf24')),
      dlByTypeText(latest.byType, latest) && React.createElement('div', { 'data-dl-by-type': '' }, _dlNote(dlByTypeText(latest.byType, latest))),
      latest.rule && !(rule && rule.qualifiedName === latest.rule) && _dlNote('Checked under the rule ' + latest.rule + '.'),
      _dlNote(dlCheckedText(latest)),
      dlListedOfText(latest) && React.createElement('div', { 'data-dl-listed-of': '' }, _dlNote(dlListedOfText(latest), '#fbbf24')),
      !latest.violationsListed ? _dlNote('The result does not list its violations.', '#fbbf24')
        : f.violations.length ? React.createElement('div', null,
            // Unmarked rows must not read as "no actions raised".
            f.violationsKnown === false ? _dlNote(DL_ACTIONS_NOT_KNOWN, '#fbbf24')
              : !f.violations.some(function(v) { return v.action; }) && _dlNote(dlNoActionText(latest, f.violationsKnown)),
            _dlViolationsTable(f.violations, openRow, setOpenRow, [rule]))
        : latest.violationCount === 0 && !dlVerdictText(latest) && _dlNote('The finding lists no violations.'),
      latest.expression && React.createElement(_DlCheckedLayout, { text: latest.expression })),
    (f.notes || []).map(function(n) { return React.createElement(React.Fragment, { key: n }, _dlNote(n, '#fbbf24')); }),
    children,
    f.history.length + f.resolved.length + (earlier || []).length > 0 && _dlFold(showHistory, function() { setShowHistory(!showHistory); },
      'History: ' + f.history.length + ' earlier ' + (f.history.length === 1 ? 'check' : 'checks'),
      React.createElement('div', null,
        f.history.length > 0 && _dlTable(['Checked', 'By', 'Result'], ['34%', '33%', '33%'], f.history.map(function(h, i) {
          return { key: i, cells: [dlDate(h.date), h.producer || 'engine not known', h.same ? 'The same as now' : 'A different result'] };
        })),
        f.resolved.length > 0 && React.createElement('div', null, _dlNote('Resolved: not reported by the latest check'),
          _dlTable(['Path', 'Kind', 'Summary', 'Last reported'], ['22%', '18%', '38%', '22%'], f.resolved.map(function(v, i) {
            return { key: i, cells: [v.relativePath, DL_KINDS[v.violationType] || v.violationType, v.summary, dlDate(v.lastConfirmed)] };
          }))),
        (earlier || []).length > 0 && _dlEarlierLayouts(earlier))));
}

// One of Resource Explorer's own checks of the folder: the same parts as _DlLayoutResult, always marked as its own.
function _DlReCheck({ check }) {
  return React.createElement('div', { 'data-dl-re-check': '', style: { marginBottom: 22 } },
    React.createElement('div', { style: { fontSize: 14, fontWeight: 700, marginTop: 14, display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' } },
      check.displayName, _dlBadge(DL_RE_MARK, '#60a5fa')),
    check.cannotSurveyWords && _dlNote(check.cannotSurveyWords, 'var(--text)'),
    _dlNote(DL_RE_NOT_EGERIA),
    React.createElement('div', { style: _DL_HDR }, 'Latest conformance'),
    _dlNote(dlReHeadline(check), 'var(--text)'),
    dlReScopeText(check) && React.createElement('div', { 'data-dl-re-scope': '' }, _dlNote('Covers: ' + dlReScopeText(check) + '.', '#fbbf24')),
    dlReUncheckedText(check) && React.createElement('div', { 'data-dl-unchecked': '' }, _dlNote(dlReUncheckedText(check), '#fbbf24')),
    dlReByTypeText(check) && _dlNote(dlReByTypeText(check)),
    _dlNote('Checked ' + dlDate(check.measured) + ', by Resource Explorer.'),
    dlRePathsText(check) && React.createElement('div', { 'data-dl-re-paths': '' }, _dlNote(dlRePathsText(check), '#fbbf24')),
    check.violations.length > 0 && _dlViolationsTable(check.violations, '', function() {}, []));
}

var _DL_LINK = { border: 'none', background: 'transparent', padding: 0, font: 'inherit', color: 'var(--accent)',
  textDecoration: 'underline', cursor: 'pointer' };
function _dlFolderLinks(label, rows, onOpenFolder) {
  return React.createElement('div', { style: { fontSize: 12, padding: '3px 0' } },
    React.createElement('span', { style: { color: 'var(--dim)' } }, label + ' '),
    rows.map(function(r, i) {
      return React.createElement(React.Fragment, { key: r.guid }, i ? ', ' : '', React.createElement('button', { 'data-dl-folder-link': r.guid,
        onClick: function() { onOpenFolder(r); }, style: _DL_LINK }, r.displayName), r.words ? ' (' + r.words + ')' : '');
    }));
}

// The folder card. `embedded`: inside a folder's details, where "follows no layout" is a single line. `place`: where the
// folder is among those with a layout, {inside, folders, note}, from the Folders view's tree; null where there is none.
function FolderLayoutCard({ folderGuid, creds, embedded, onNavigate, resolveNav, place, onOpenFolder }) {
  var nav = { onNavigate: onNavigate, resolveNav: resolveNav };
  var _a = React.useState(0), attempt = _a[0], setAttempt = _a[1];
  var _e = React.useState(false), showEarlier = _e[0], setShowEarlier = _e[1];
  var s = _useDlJson('/api/tech-catalog/folders/' + encodeURIComponent(folderGuid) + '/layout', creds, attempt);
  if (s.loading) return _dlNote('Reading the directory layout…');
  if (s.error) return React.createElement('div', null, _dlNote(dlFailedText('Couldn’t read this folder’s layout', s), '#f87171'),
    React.createElement('button', { onClick: function() { setAttempt(attempt + 1); }, style: _DL_BTN }, '↻ Try again'));
  var d = s.data;
  if (d.state !== 'read') return _dlNote(d.words, '#fbbf24');
  var layouts = d.layouts, only = layouts.length === 1 ? layouts[0] : null, distinct = dlByLayout(layouts), own = d.resourceExplorerChecks || [];
  function titleOf(x) {
    var shared = layouts.filter(function(y) { return y.guid === x.guid; }).length > 1;
    return (x.displayName || x.qualifiedName) + (shared ? ' · ' + (x.rule ? x.rule.displayName || x.rule.qualifiedName : 'no rule') : '');
  }
  var about = React.createElement(React.Fragment, null,
    (d.notes || []).map(function(n) { return React.createElement(React.Fragment, { key: n }, _dlNote(n, '#fbbf24')); }),
    d.proposed && React.createElement('div', null,
      React.createElement('div', { style: _DL_HDR }, 'Proposed layout'),
      _dlNote(typeof d.proposed.homogeneity === 'number' ? 'Homogeneity ' + d.proposed.homogeneity + '%.'
        : d.proposed.siblingDirectoryCount === 0 ? 'Homogeneity not measured: there were no sibling directories to compare with.'
        : 'Homogeneity not recorded.'),
      _dlNote(dlDatesText(d.proposed)), _dlPre(d.proposed.template || 'No template recorded.')));
  return React.createElement('div', { className: 'dl-folder-card', style: { minWidth: 0, overflowWrap: 'anywhere' } },
    !embedded && React.createElement('div', { style: { display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' } },
      React.createElement('span', { style: { fontSize: 16, fontWeight: 700 } }, d.folder.displayName), _dlViewButton(d.folder, nav),
      React.createElement(_DlCopyLink, { open: { folder: folderGuid } })),
    !embedded && d.folder.path && _dlNote(d.folder.path),
    place && place.inside && _dlFolderLinks('Inside', [place.inside], onOpenFolder),
    place && place.note && _dlNote('This folder is ' + place.note + '.', '#fbbf24'),
    place && place.folders.length > 0 && _dlFolderLinks('Folders inside with their own layout:', place.folders, onOpenFolder),
    // On a folder's own details (embedded), View ↗ leads to its layout on the Directory Layouts tab.
    embedded && only && only.guid && React.createElement('div', { style: { display: 'flex', justifyContent: 'flex-end' } },
      _dlViewButton({ guid: only.guid, typeName: 'DirectorySchemaType', displayName: only.displayName || only.qualifiedName }, nav)),
    d.couldntTell ? React.createElement('div', { 'data-dl-couldnt-tell': '' }, _dlNote(d.couldntTell, '#fbbf24'))
      : !layouts.length && !own.length && React.createElement('div', { 'data-dl-no-layout': '' }, _dlNote(DL_NO_LAYOUT)),
    layouts.length > 1 && _dlNote(distinct.length > 1 ? 'This folder follows ' + distinct.length + ' layouts, and is checked against each.'
      : 'This folder follows one layout under ' + layouts.length + ' rules, with a result for each.', 'var(--text)'),
    (d.rulesWithoutLayout || []).map(function(r) {
      return React.createElement(React.Fragment, { key: r.guid }, _dlNote('The rule ' + r.displayName + ' also governs this folder, but has no layout, so it checks nothing.', '#fbbf24'));
    }),
    only ? React.createElement(_DlLayoutResult, { section: only, nav: nav, earlier: d.earlierLayouts }, about)
      : layouts.map(function(x) {
          return React.createElement(_DlLayoutResult, { key: x.guid + '|' + ((x.rule || {}).guid || ''), section: x, titled: titleOf(x), nav: nav });
        }),
    !only && about,
    !only && d.earlierLayouts.length > 0 && _dlFold(showEarlier, function() { setShowEarlier(!showEarlier); }, 'Earlier layouts', _dlEarlierLayouts(d.earlierLayouts)),
    own.map(function(c, i) { return React.createElement(_DlReCheck, { key: 're-' + i, check: c }); }),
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
  if (s.error) return _dlNote(dlFailedText('Couldn’t read this layout', s), '#f87171');
  var d = s.data;
  if (d.state !== 'read') return _dlNote(d.words, '#fbbf24');
  var st = d.schemaType;
  return React.createElement('div', { style: { minWidth: 0, overflowWrap: 'anywhere' } },
    React.createElement('div', { style: { fontSize: 18, fontWeight: 700 } }, st.displayName || st.qualifiedName + ' ',
      React.createElement('button', { 'data-dl-refresh': '', title: 'Read this layout again', style: Object.assign({ marginLeft: 8 }, _DL_BTN),
        onClick: function() { setRefreshed(refreshed + 1); } }, '↻')),
    dlRememberedText(d) && _dlNote('Rules and folders ' + dlRememberedText(d) + '. ↻ reads them again.'),
    _dlDescribed(st.description, 'var(--text)'),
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
    d.mermaidGraph && React.createElement('button', { onClick: function() { setGraph(!graph); }, style: _DL_BTN }, graph ? 'Show the tree' : 'Show the graph'),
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

// `tree` (the Folders view): {depth, dim, toggle: {open, flip} or null, name}; left out in the Layouts view.
function _dlListRow(guid, selected, onClick, title, lines, tree) {
  var t = tree || {}, flip = t.toggle;
  return React.createElement('div', { key: guid, className: 'tree-item' + (guid === selected ? ' sel' : ''), 'data-dl-row': guid, tabIndex: 0,
      onClick: onClick, onKeyDown: function(e) {
        if (e.target !== e.currentTarget) return;                   // the open/close button answers its own keys
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onClick(); }
        if (flip && ((e.key === 'ArrowLeft' && flip.open) || (e.key === 'ArrowRight' && !flip.open))) { e.preventDefault(); flip.flip(); }
      }, style: { display: 'block', minWidth: 0, padding: '6px 10px', paddingLeft: 10 + (t.depth || 0) * 18, whiteSpace: 'normal', overflowWrap: 'anywhere', opacity: t.dim ? 0.55 : 1 } },
    React.createElement('div', { style: { fontSize: 13 } },
      flip && React.createElement('button', { 'data-dl-toggle': guid, 'aria-expanded': flip.open, 'aria-label': (flip.open ? 'Close ' : 'Open ') + title,
        onClick: function(e) { e.stopPropagation(); flip.flip(); },
        style: { border: 'none', background: 'transparent', color: 'inherit', padding: '0 6px 0 0', cursor: 'pointer', font: 'inherit' } }, flip.open ? '▾' : '▸'),
      title),
    lines.filter(Boolean).map(function(l, i) {
      return React.createElement('div', { key: i, style: { fontSize: 11, color: l.color || 'var(--dim)', marginTop: 2 } }, l.text || l);
    }));
}

// One version of a folder layout specification: its version, the rules bound to it with their folders, and its tree
// or graph. Shown as one column of several, so versions read side by side.
function _DlSpecVersion({ guid, creds, attempt, nav, onOpenFolder, listed, onOpenSpec }) {
  var s = _useDlJson('/api/tech-catalog/layout-specifications/' + encodeURIComponent(guid), creds, attempt);
  var _g = React.useState(false), graph = _g[0], setGraph = _g[1];
  var _f = React.useState({}), flipped = _f[0], setFlipped = _f[1];
  if (s.loading) return _dlNote('Loading…');
  if (s.error) return _dlNote(dlFailedText('Couldn’t read this version', s), '#f87171');
  var d = s.data;
  if (d.state !== 'read') return _dlNote(d.words, '#fbbf24');
  var rows = dlSpecTreeRows(d.tree, flipped);
  return React.createElement('div', { 'data-dl-spec-version': d.version || '', style: { minWidth: 280, flex: '1 1 0', overflowWrap: 'anywhere' } },
    React.createElement('div', { style: { fontSize: 14, fontWeight: 700, display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' } },
      'Version ' + (d.version || 'not recorded'), _dlViewButton({ guid: d.guid, typeName: 'DataFolderLayoutSpecification', displayName: d.displayName }, nav)),
    _dlDescribed(d.description),
    (d.extends || []).length > 0 && React.createElement('div', { 'data-dl-extends': '', style: { fontSize: 12, margin: '4px 0' } }, 'Extends ',
      d.extends.map(function(b, i) {
        var name = b.layout + (b.version ? ' ' + b.version : '');
        return React.createElement(React.Fragment, { key: name }, i ? ', ' : '',
          (listed || []).indexOf(b.layout) === -1 ? name
            : React.createElement('button', { 'data-dl-extends-link': b.layout, style: _DL_LINK, onClick: function() { onOpenSpec(b.layout); } }, name));
      })),
    React.createElement('div', { style: _DL_HDR }, 'Standard'),
    d.rules.length === 0 ? _dlNote('No layout-standard rule is bound to this version, so no folder is checked against it.', '#fbbf24')
      : d.rules.map(function(r) {
          return React.createElement('div', { key: r.guid, 'data-dl-spec-rule': r.qualifiedName, style: { marginBottom: 6 } },
            React.createElement('div', { style: { fontSize: 12, fontWeight: 600 } }, r.displayName + ' ', _dlBadge(r.enforcementMode || 'mode not recorded')),
            r.folders === null ? _dlNote('Its folders couldn’t be read.', '#fbbf24')
              : r.folders.length ? _dlFolderLinks('Folders:', r.folders, onOpenFolder) : _dlNote('No folder is governed by it.'));
        }),
    React.createElement('div', { style: _DL_HDR }, 'Layout'),
    d.mermaidGraph && React.createElement('button', { onClick: function() { setGraph(!graph); }, style: _DL_BTN }, graph ? 'Show the tree' : 'Show the graph'),
    graph ? React.createElement(MermaidDiagram, { code: d.mermaidGraph, label: 'Folder layout specification ' + (d.version || '') })
      : rows.length ? _dlTable(['Name pattern', 'Rule', 'Tokens'], ['50%', '22%', '28%'], rows.map(function(r) {
          return { key: r.id, cells: [_dlSpecNameCell(r, _dlFlip(setFlipped)), r.kinds,
            r.tokens + (r.contentFields ? (r.tokens ? ' · ' : '') + r.contentFields + ' content fields' : '')] };
        }))
      : _dlNote('This specification places nothing.'));
}

// A layout: what it is for, where it comes from, and its published versions side by side, oldest first. A version can be hidden
// to compare two. A link that names a version opens with only that one shown.
function _DlSpecLayout({ layout, creds, attempt, nav, onOpenFolder, listed, onOpenSpec, version, known }) {
  var _h = React.useState(function() {
    var others = {}, all = layout.versions || [];
    if (version && all.some(function(v) { return v.version === version; }))
      all.forEach(function(v) { if (v.version !== version) others[v.guid] = true; });
    return others;
  }), hidden = _h[0], setHidden = _h[1];
  var versions = layout.versions || [];
  var shown = versions.filter(function(v) { return !hidden[v.guid]; });
  return React.createElement('div', { 'data-dl-spec-layout': layout.layout, style: { minWidth: 0 } },
    React.createElement('div', { style: { fontSize: 18, fontWeight: 700, display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' } }, layout.layout,
      React.createElement(_DlCopyLink, { open: { spec: layout.layout, version: version } })),
    _dlNote([dlSourceText(layout), layout.status && 'status: ' + layout.status, dlChecksText(layout), dlPublishedText(layout, known)].filter(Boolean).join(' · ')),
    layout.source && layout.source !== 'published' && _dlDescribed(layout.description),
    layout.extends.length > 0 && React.createElement('div', { 'data-dl-extends': '', style: { fontSize: 12, margin: '4px 0' } }, 'Extends ',
      layout.extends.map(function(name, i) {
        return React.createElement(React.Fragment, { key: name }, i ? ', ' : '', listed.indexOf(name) === -1 ? name
          : React.createElement('button', { 'data-dl-extends-link': name, style: _DL_LINK, onClick: function() { onOpenSpec(name); } }, name));
      })),
    version && !versions.some(function(v) { return v.version === version; }) && _dlNote('Version ' + version + ' isn’t among its published versions.', '#fbbf24'),
    versions.length === 0 && React.createElement('div', { 'data-dl-not-published': '' }, _dlNote(dlUnpublishedNote(layout, known), layout.error || !known ? '#fbbf24' : null)),
    versions.length > 1 && React.createElement('div', { style: { display: 'flex', gap: 10, flexWrap: 'wrap', fontSize: 12 } },
      versions.map(function(v) {
        return React.createElement('label', { key: v.guid, style: { display: 'flex', gap: 4, alignItems: 'center' } },
          React.createElement('input', { type: 'checkbox', checked: !hidden[v.guid], 'data-dl-spec-show': v.version,
            onChange: function() { setHidden(function(m) { var n = Object.assign({}, m); if (n[v.guid]) delete n[v.guid]; else n[v.guid] = true; return n; }); } }),
          v.version || 'version not recorded');
      })),
    React.createElement('div', { 'data-dl-spec-columns': shown.length, style: { display: 'flex', gap: 18, overflowX: 'auto', alignItems: 'flex-start', marginTop: 8 } },
      shown.map(function(v) {
        return React.createElement(_DlSpecVersion, { key: v.guid + '-' + attempt, guid: v.guid, creds: creds, attempt: attempt, nav: nav, onOpenFolder: onOpenFolder,
          listed: listed, onOpenSpec: onOpenSpec });
      })));
}

function DirectoryLayoutsView({ creds, navTarget, onNavigate, resolveNav }) {
  var _w = useResizable(320, null, null, 'DirectoryLayoutsView.sideW'), sideW = _w[0], onDivDown = _w[1];
  var _q = React.useState(''), filter = _q[0], setFilter = _q[1];
  var _p = React.useState(false), onlyProblems = _p[0], setOnlyProblems = _p[1];
  // What is open: {folder, name, from: {guid, name} (the layout it was opened from)} or {layout}; null for nothing.
  var _o = React.useState(null), open = _o[0], setOpen = _o[1];
  var _v = React.useState('folders'), view = _v[0], setView = _v[1];
  function show(o) {
    setOpen(o && (o.folder || o.layout || o.spec) ? o : null);
    if (o && (o.spec || o.all)) setView('specifications');
    else if (o && (o.layout || o.from)) setView('layouts'); else if (o && o.folder) setView('folders');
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
    if (!navTarget || !(navTarget.guid || navTarget.layouts) || navTarget.tab !== 'directory-layouts') return;
    var o = navTarget.layouts ? (navTarget.layouts.layout ? { spec: navTarget.layouts.layout, version: navTarget.layouts.version } : { all: true })
      : navTarget.folderLayout ? { folder: navTarget.guid, name: navTarget.displayName } : { layout: navTarget.guid };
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
      if (/[?&](guid|view)=/.test(window.location.search)) history.replaceState(st, '', dlLinkTo(window.location.pathname, null));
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
  var all = _useDlJson('/api/tech-catalog/layouts', creds, attempt);
  var allLayouts = all.data ? all.data.layouts : [];
  var specs = React.useMemo(function() { return dlPublishedOf(all); }, [all]);
  var specLayouts = specs.data && specs.data.state === 'read' ? specs.data.layouts : [];
  // The folders bound to a specification (0583) are read per version, as a layout's are, two at once.
  var _su = React.useState({}), specUses = _su[0], setSpecUses = _su[1];
  React.useEffect(function() {
    setSpecUses({});
    var guids = dlSpecItems(specLayouts, null).map(function(i) { return i.guid; });
    if (!guids.length) return;
    var cancelled = false, next = 0;
    function one() {
      if (cancelled || next >= guids.length) return Promise.resolve();
      var g = guids[next++];
      return _dlFetch('/api/tech-catalog/layout-specifications/' + encodeURIComponent(g) + '/use' + (attempt ? '?fresh=true' : ''), creds)
        .catch(function() { return { useRead: false }; })           // could not be read: "not read", not a count
        .then(function(u) { if (!cancelled) setSpecUses(function(m) { var n = Object.assign({}, m); n[g] = u; return n; }); })
        .then(one);
    }
    one(); one();
    return function() { cancelled = true; };
  }, [specs.data, creds, attempt]);
  // The folders Resource Explorer checked itself come last: asked for once the lists above are on screen.
  var reStarted = !s.loading && !specs.loading;
  var reChecks = _useDlJson(reStarted ? '/api/tech-catalog/resource-explorer-layout-checks' + (attempt ? '?fresh=true' : '') : null, creds, attempt);
  var folderItems = items.concat(dlSpecItems(specLayouts, specUses));
  folderItems = folderItems.concat(dlReItem(reChecks, reStarted) || []);
  var folders = dlFolderRows(folderItems), tree = dlFolderTree(folders);
  var _c = React.useState({}), closed = _c[0], setClosed = _c[1];   // {folder GUID: true}: every row starts open
  var readingFolders = folderItems.some(function(i) { return i.useRead === null; });
  var problems = _useDlProblems(folders, creds, attempt);
  // What is open, when it belongs to the tab being shown: another tab must not keep the last one's page beside its list.
  var shown = open && (open.spec ? 'specifications' : open.layout || open.from ? 'layouts' : 'folders') === view ? open : null;
  var selected = shown && (shown.folder || shown.layout);
  var isFolders = view === 'folders', isSpecs = view === 'specifications';
  // The open element is published for the Promise/Memento toggle (the address) and for "Back" after a View.
  var openName = !open ? '' : open.folder ? ((folders.filter(function(f) { return f.guid === open.folder; })[0] || {}).displayName || open.name || '')
    : (items.filter(function(i) { return i.guid === open.layout; })[0] || {}).displayName || '';
  React.useEffect(function() {
    var none = { view: null, layout: null, version: null };
    window.__egeriaNavExtra = Object.assign(none, selected ? { guid: selected, view: shown.folder ? 'folder-layout' : null }
      : isSpecs ? { view: 'layouts', layout: (shown && shown.spec) || null, version: (shown && shown.version) || null } : {});
    window.__egeriaNavView = selected ? { guid: selected, label: openName } : {};
    return function() { window.__egeriaNavExtra = {}; window.__egeriaNavView = {}; };
  }, [selected || '', openName, isSpecs, (shown && shown.spec) || '', (shown && shown.version) || '']);
  var q = filter.trim().toLowerCase();
  var foundFolders = dlShownNodes(tree, q, false, problems).filter(function(n) { return !n.dim; }).map(function(n) { return n.row; });
  var narrowed = !!q || onlyProblems;                  // a closed row must not hide a match, so nothing is closed then
  var shownFolders = dlShownNodes(tree, q, onlyProblems, problems);
  function placeOf(guid) {
    var node = tree.filter(function(n) { return n.row.guid === guid; })[0];
    if (!node) return null;
    return { inside: node.above[0] || null, note: dlByPathText(node), folders: tree.filter(function(n) { return n.above[0] && n.above[0].guid === guid; })
      .map(function(n) { return { guid: n.row.guid, displayName: n.row.displayName, words: dlProblemState(problems[n.row.guid]).words }; }) };
  }
  var shownLayouts = items.filter(function(i) {
    return dlMatches(q, [i.displayName].concat((i.folders || []).reduce(function(out, f) { return out.concat([f.displayName, f.path]); }, [])));
  });
  var publishedKnown = !!(specs.data && specs.data.state === 'read');
  var shownSpecs = allLayouts.filter(function(l) {
    return dlMatches(q, [l.layout, l.description, dlChecksText(l), dlSourceText(l)].concat((l.versions || []).map(function(v) { return v.version; })));
  });
  var oldUnread = !s.loading && (s.error ? dlFailedText('The directory layouts of the older model could not be read', s)
    : data && data.state !== 'read' ? data.words : '');
  var specsUnread = dlSpecsUnread(specs);
  var incomplete = isFolders ? dlFoldersIncomplete(folderItems, data && data.capped)
    .concat([oldUnread, specsUnread].filter(function(w, i, all) { return w && folderItems.length && all.indexOf(w) === i; })) : [];
  var leftOut = isFolders && onlyProblems ? dlLeftOutText(foundFolders, problems) : '';
  // Why the list of layouts isn't whole: Egeria's part, or pyegeria's.
  var listNotes = !isSpecs || !all.data ? [] : [
    specs.error ? dlFailedText('Couldn’t read the published layouts', specs) : !publishedKnown ? specs.data.words : '', all.data.files.words].filter(Boolean);
  var listMsg = isSpecs ? (all.loading ? _dlNote('Loading…')
      : all.error ? _dlNote(dlFailedText('Couldn’t read the layouts', all), '#f87171')
      : allLayouts.length && !shownSpecs.length ? _dlNote('No matches.')
      : !allLayouts.length && !listNotes.length ? _dlNote(DL_NO_SPECIFICATIONS) : null)
    : isFolders ? (!folderItems.length ? (s.loading || specs.loading ? _dlNote('Loading…')
          : s.error ? _dlNote(dlFailedText('Couldn’t read directory layouts', s), '#f87171')
          : specsUnread ? _dlNote(specsUnread, '#fbbf24')
          : data.state !== 'read' ? _dlNote(data.words, '#fbbf24')
          : _dlNote(DL_NO_FOLDERS))
        : shownFolders.length || incomplete.length || leftOut ? null
        : _dlNote(!folders.length ? 'No folder follows a directory layout or a folder layout specification.'
          : onlyProblems && foundFolders.length ? 'No folder here has problems.' : 'No matches.'))
    : s.loading ? _dlNote('Loading…')
    : s.error ? _dlNote(dlFailedText('Couldn’t read directory layouts', s), '#f87171')
    : data.state !== 'read' ? _dlNote(data.words, '#fbbf24')
    : !items.length ? _dlNote(specLayouts.length ? DL_LAYOUTS_NONE_SPECS : DL_NO_LAYOUTS)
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
        tabButton('folders', 'Folders'), tabButton('specifications', 'Layouts'), tabButton('layouts', 'Found by surveys')),
      React.createElement('div', { className: 'search-wrap', style: { display: 'flex', gap: 6 } },
        React.createElement('input', { className: 'search-input', type: 'search', value: filter,
          placeholder: isFolders ? 'Filter by folder, path or layout…' : isSpecs ? 'Filter by name or description…' : 'Filter by layout or folder…',
          onChange: function(e) { setFilter(e.target.value); } }),
        React.createElement('button', { onClick: function() { setAttempt(attempt + 1); }, title: 'Refresh', style: _DL_BTN }, '↻')),
      isFolders && React.createElement('label', { style: { fontSize: 12, padding: '2px 10px 6px', display: 'flex', gap: 6, alignItems: 'center' } },
        React.createElement('input', { type: 'checkbox', checked: onlyProblems, 'data-dl-only-problems': '',
          onChange: function(e) { setOnlyProblems(e.target.checked); } }), 'only with problems'),
      React.createElement('div', { style: { overflowY: 'auto', flex: 1, padding: listMsg ? '0 10px' : 0 } },
        listMsg,
        incomplete.concat(leftOut || [], listNotes).map(function(w) {
          return React.createElement('div', { key: w, style: { padding: '0 10px' } }, _dlNote(w, '#fbbf24'));
        }),
        view === 'layouts' && !listMsg && React.createElement('div', { 'data-dl-found-note': '', style: { padding: '0 10px' } }, _dlNote(DL_FOUND_NOTE)),
        isSpecs && specs.data && specs.data.capped && _dlNote('Not every published layout is shown: the list is incomplete.', '#fbbf24'),
        view === 'layouts' && data && data.capped && _dlNote('Showing the first ' + items.length + ': the list is incomplete.', '#fbbf24'),
        isFolders ? dlOpenNodes(shownFolders, narrowed ? {} : closed).map(function(n, i, all) {
            var f = n.row, p = dlProblemState(problems[f.guid]), below = dlBelowState(n.below, problems, readingFolders);
            // The folders in between, which follow no layout: named once above those they hold.
            var j = i - 1, path = n.between.join('/');
            while (j >= 0 && all[j].depth > n.depth) j--;            // the row before it at its own level, past what is under that
            var said = j >= 0 && all[j].depth === n.depth && all[j].between.join('/') === path;
            return React.createElement(React.Fragment, { key: f.guid },
              path && !said && React.createElement('div', { 'data-dl-between': '', style: { fontSize: 11, color: 'var(--dim)', padding: '4px 10px 0', paddingLeft: 10 + n.depth * 18 } }, path + '/'),
              _dlListRow(f.guid, selected, function() { go({ folder: f.guid, name: f.displayName }); }, f.displayName,
                [f.path, dlFolderLayoutsText(f, problems[f.guid]), f.checks.length > 0 && { text: dlReMarkText(f.checks), color: '#60a5fa' },
                  { text: dlRowProblemsText(p, below), color: p.kind === 'problems' || (below && (below.count || below.re)) ? '#fbbf24' : null },
                  dlByPathText(n)],
                { depth: n.depth, dim: n.dim, toggle: !n.below.length || narrowed ? null : { open: !closed[f.guid], flip: function() {
                  setClosed(function(c) { var m = Object.assign({}, c); if (m[f.guid]) delete m[f.guid]; else m[f.guid] = true; return m; });
                } } }));
          })
          : isSpecs ? shownSpecs.map(function(l) {
            return _dlListRow('spec:' + l.layout, shown && shown.spec ? 'spec:' + shown.spec : null, function() { go({ spec: l.layout }); },
              l.layout, [[dlChecksText(l), dlSourceText(l)].filter(Boolean).join(' · '), { text: l.error ? 'Its file can’t be read' : dlPublishedText(l, publishedKnown), color: l.error ? '#fbbf24' : l.versions.length ? '#4ade80' : null }]);
          })
          : shownLayouts.map(function(i) {
            var names = dlFirstFolders(i);
            return _dlListRow(i.guid, selected, function() { go({ layout: i.guid }); }, i.displayName, [dlUseText(i), names && 'Folders: ' + names]);
          }),
        isFolders && !listMsg && React.createElement('div', { style: { padding: '0 10px' } }, _dlNote('A folder that follows no directory layout or folder layout specification isn’t listed here, unless Resource Explorer published a check of it.')),
        isFolders && React.createElement('div', { 'data-dl-re-publish': '', style: { padding: listMsg ? 0 : '0 10px' } }, _dlNote(DL_RE_PUBLISH_NOTE)))),
    React.createElement(ResizeDivider, { onMouseDown: onDivDown }),
    React.createElement('div', { className: 'main', style: { minWidth: 0, overflowY: 'auto', padding: '16px 22px' } },
      shown && shown.folder ? React.createElement('div', null,
          shown.from && React.createElement('button', { 'data-dl-from': '', style: _DL_BTN, onClick: function() { go({ layout: shown.from.guid }); } },
            '← ' + (shown.from.name || 'Layout')),
          React.createElement(FolderLayoutCard, { key: shown.folder + '-' + attempt, folderGuid: shown.folder, creds: creds, onNavigate: onNavigate, resolveNav: resolveNav,
            place: placeOf(shown.folder), onOpenFolder: function(f) { go({ folder: f.guid, name: f.displayName }); } }))
        : shown && shown.spec ? (function() {
            var l = allLayouts.filter(function(x) { return x.layout === shown.spec; })[0];
            return l ? React.createElement(_DlSpecLayout, { key: shown.spec + '-' + (shown.version || '') + '-' + attempt, layout: l, version: shown.version, known: publishedKnown, creds: creds, attempt: attempt,
                listed: allLayouts.map(function(x) { return x.layout; }), onOpenSpec: function(name) { go({ spec: name }); },
                nav: { onNavigate: onNavigate, resolveNav: resolveNav }, onOpenFolder: function(f) { go({ folder: f.guid, name: f.displayName }); } })
              : all.loading ? _dlNote('Loading…') : _dlNote('There is no layout called ' + shown.spec + ' in the list. It may not be published here, or you may not see it.', '#fbbf24');
          })()
        : shown && shown.layout ? React.createElement(_DlLayoutDetail, { key: shown.layout, guid: shown.layout, creds: creds, attempt: attempt,
          onNavigate: onNavigate, resolveNav: resolveNav,
          onOpenFolder: function(f) { go({ folder: f.guid, name: f.displayName, from: { guid: shown.layout, name: openName } }); } })
        : !isSpecs && data && data.state !== 'read' ? _dlNote(data.words, '#fbbf24')
        : _dlNote(isFolders ? 'Select a folder to see how it follows its directory layout.'
          : isSpecs ? 'Select a layout to see what it is for and which versions are published.' : 'Select a directory layout to see it.')));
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

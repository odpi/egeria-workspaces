/* SPDX-License-Identifier: Apache-2.0
 * Copyright Contributors to the ODPi Egeria project.
 *
 * reference-data-editor.js: the entries of a reference data list, and the forms to change them. Shared by quickstart and
 * freshstart; loaded after egeria-shared-ui.js, whose signed-in calls it uses. The server (valid_value_editor_handler.py)
 * says who may change what and checks it again on every change, so a button that isn't shown is a kindness, not the rule.
 *
 *   ReferenceDataListEditor({ guid, onChanged })   the list's entries in order, with the forms
 *   ReferenceDataListEditor({ property, onChanged, onRead })   the same for the allowed values of a property
 *   ReferenceDataNewList({ onCreated }, refresh)    a button that creates a list, beside the Refresh button it is given; its form
 *                                                  takes a line of its own. Those who can't create a list get Refresh alone
 */

var RD_API = '/api/valid-value-editor';
var RD_STATUS = { DRAFT: 'Draft', PROPOSED: 'Proposed', APPROVED: 'Approved', ACTIVE: 'Active', DEPRECATED: 'Deprecated' };
var RD_RETIRED = 'DEPRECATED';
var RD_RETIRE_NOTE = 'Egeria still accepts a deprecated value. The entry stays in the list, marked with your reason.';
var RD_FIELD = { display: 'block', width: '100%', boxSizing: 'border-box', fontSize: 12, padding: '4px 8px', borderRadius: 4,
                 border: '1px solid var(--border)', background: 'var(--bg)', color: 'var(--text)', fontFamily: 'inherit' };

function rdStatusName(status) { return !status ? 'No status' : RD_STATUS[status] || status; }

// The fields of a form that the person changed. A reason goes along only while the entry is, or becomes, deprecated.
function rdChanged(opened, form) {
  var out = {};
  ['displayName', 'preferredValue', 'description', 'scope', 'usage'].forEach(function(name) {
    if (form[name] !== undefined && form[name].trim() !== (opened[name] || '')) out[name] = form[name];
  });
  if (form.isCaseSensitive !== undefined && form.isCaseSensitive !== opened.isCaseSensitive) out.isCaseSensitive = form.isCaseSensitive;
  if (form.contentStatus && form.contentStatus !== opened.contentStatus) out.contentStatus = form.contentStatus;
  if (form.contentStatus === RD_RETIRED && (form.retiredReason || '').trim() !== (opened.retiredReason || '')) out.retiredReason = form.retiredReason;
  return out;
}

// The statuses to choose from. The one an entry has is always among them, also when it isn't one the Portal offers.
function rdStatusChoices(offered, now) {
  var all = offered.indexOf(now) === -1 ? [now].concat(offered) : offered;
  return all.map(function(s) { return React.createElement('option', { key: s || 'none', value: s }, rdStatusName(s)); });
}

function rdSend(method, path, creds, body, fallback) {
  return _feedbackJson(RD_API + path, creds, { method: method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }, fallback);
}

function rdLabel(words, control, hint) {
  return React.createElement('label', { style: { display: 'block', fontSize: 11, color: 'var(--dim)', marginBottom: 8 } }, words, control,
    hint && React.createElement('span', { style: { display: 'block', marginTop: 2 } }, hint));
}

/* One form for a new entry, an entry or the list itself. `kind`: 'new', 'entry' or 'list'. */
function rdForm(kind, form, set, offered, opened, busy, problem, onSave, onCancel, property, atEnd) {
  function field(name) { return function(e) { var v = e.target.value, one = {}; one[name] = v; set(one); }; }
  function input(name, fixed) { return React.createElement('input', { type: 'text', value: form[name] || '', disabled: busy || !!fixed, onChange: field(name), style: RD_FIELD }); }
  var missing = kind === 'new' ? !(form.preferredValue || '').trim() : !(form.displayName || '').trim();
  var retiring = kind !== 'new' && form.contentStatus === RD_RETIRED;
  if (kind === 'entry' && !(form.preferredValue || '').trim()) missing = true;
  if (retiring && opened.contentStatus !== RD_RETIRED && !(form.retiredReason || '').trim()) missing = true;
  if (retiring && opened.retiredReason && !(form.retiredReason || '').trim()) missing = true;
  var title = kind === 'new' ? (property ? 'New value' : 'New entry') : kind === 'list' ? 'Edit the list' : 'Edit ' + (opened.displayName || opened.preferredValue);
  return React.createElement('div', { role: 'group', 'aria-label': title,
      style: { border: '1px solid var(--border)', borderRadius: 6, padding: 12, margin: '8px 0', maxWidth: 560 } },
    React.createElement('div', { style: { fontWeight: 600, fontSize: 13, marginBottom: 8 } }, title),
    kind !== 'list' && rdLabel('Value', input('preferredValue', property && kind === 'entry'), property && kind === 'entry'
      ? 'A saved value can\u2019t be changed. Deprecate it and add another.' : 'What is stored and exchanged.'),
    kind === 'new' && property && rdLabel('For type', input('forType'), 'The Egeria type it is for, such as Project. Leave it empty for every type.'),
    rdLabel('Name', input('displayName'), kind === 'new' ? 'What people see. Leave it empty to use the value.' : null),
    rdLabel('Description', React.createElement('textarea', { rows: 2, value: form.description || '', disabled: busy, onChange: field('description'), style: RD_FIELD })),
    !property && rdLabel('Scope', input('scope'), 'Where it is used.'),
    kind !== 'list' && React.createElement('label', { style: { display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, marginBottom: 8 } },
      React.createElement('input', { type: 'checkbox', checked: !!form.isCaseSensitive, disabled: busy,
        onChange: function(e) { set({ isCaseSensitive: e.target.checked }); } }), 'Capital and small letters matter'),
    kind !== 'new' && rdLabel('Status', React.createElement('select', { value: form.contentStatus || '', disabled: busy, onChange: field('contentStatus'), style: RD_FIELD },
      rdStatusChoices(offered, opened.contentStatus || ''))),
    retiring && rdLabel('Why is it deprecated?', input('retiredReason'), RD_RETIRE_NOTE),
    kind === 'new' && React.createElement('div', { style: { fontSize: 11, color: 'var(--dim)', marginBottom: 8 } }, atEnd ? 'It is added at the end of the list as a draft.'
      : 'It is added as a draft, in order of name. With Change order you can move it.'),
    React.createElement('div', { style: { display: 'flex', gap: 8 } },
      React.createElement('button', { type: 'button', className: 'btn-sm', disabled: busy || missing, onClick: onSave }, busy ? 'Saving\u2026' : kind === 'new' ? (property ? 'Add value' : 'Add entry') : 'Save'),
      React.createElement('button', { type: 'button', className: 'btn-sm', disabled: busy, onClick: onCancel }, 'Cancel')),
    _feedbackProblem(problem));
}

function ReferenceDataListEditor({ guid, property, onChanged, onRead }) {
  var readPath = property ? '/properties/' + encodeURIComponent(property) : '/lists/' + encodeURIComponent(guid);
  var creds = _useFeedbackCreds();
  var _d = React.useState(null),  data = _d[0],    setData = _d[1];
  var _r = React.useState(''),    readErr = _r[0], setReadErr = _r[1];
  var _e = React.useState(null),  edit = _e[0],    setEdit = _e[1];        // null | { kind, opened, form }
  var _o = React.useState(null),  order = _o[0],   setOrder = _o[1];       // null | the GUIDs in the order being made
  var _b = React.useState(false), busy = _b[0],    setBusy = _b[1];
  var _p = React.useState(''),    problem = _p[0], setProblem = _p[1];
  var _s = React.useState(''),    said = _s[0],    setSaid = _s[1];
  var shown = React.useRef(readPath); shown.current = readPath;                   // an answer for a list no longer shown is dropped

  function take(d) {
    var now = d.entries.map(function(e) { return e.guid; }).join(), then = data && data.entries.map(function(e) { return e.guid; }).join();
    if (order && now !== then) { setOrder(null); setSaid('The list was changed by somebody else, so your new order was dropped.'); }
    setData(d); if (onRead) onRead(d.entries);
  }
  function read(keepSaid) {
    var asked = readPath;
    setReadErr(''); if (!keepSaid) setSaid('');
    return _feedbackJson(RD_API + readPath, creds, undefined, 'Couldn\u2019t read the list')
      .then(function(d) { if (shown.current === asked) take(d); })
      .catch(function(e) { if (shown.current === asked) setReadErr(e.message); });
  }
  // Signing in again as the same person reads the list again and keeps an open form; a change being sent reads it anyway.
  var user = (creds && creds.userId) || '', openFor = React.useRef(null);
  React.useEffect(function() {
    var same = openFor.current === readPath + ' ' + user;
    openFor.current = readPath + ' ' + user;
    if (same) { if (!busy) read(true); return; }
    setData(null); setEdit(null); setOrder(null); setProblem(''); setBusy(false);
    read();
  }, [readPath, user, creds && creds.token]);

  // Sends one change. What was typed stays when it is refused.
  function send(method, path, body, fallback, words, whole) {
    var asked = readPath;
    setBusy(true); setProblem('');
    return rdSend(method, path, creds, body, fallback).then(function(d) {
      if (onChanged) onChanged();
      if (shown.current !== asked) return;
      setEdit(null); setOrder(null); order = null; setSaid(words);
      if (whole) take(d); else return read(true);
    }).catch(function(e) { if (shown.current === asked) setProblem(e.message); })
      .finally(function() { if (shown.current === asked) setBusy(false); });
  }

  function open(kind, opened) {
    setProblem(''); setSaid(''); setOrder(null);
    setEdit({ kind: kind, opened: opened || {}, form: kind === 'new' ? {} : {
      displayName: opened.displayName, preferredValue: kind === 'entry' ? opened.preferredValue : undefined, description: opened.description,
      scope: opened.scope, contentStatus: opened.contentStatus, retiredReason: opened.retiredReason,
      isCaseSensitive: kind === 'entry' ? opened.isCaseSensitive : undefined } });
  }
  function save() {
    if (edit.kind === 'new') {
      return send('POST', '/lists/' + encodeURIComponent(data.list.guid) + '/entries', edit.form, 'Couldn\u2019t add it', 'Added as a draft.', true);
    }
    var changed = rdChanged(edit.opened, edit.form);
    if (!Object.keys(changed).length) { setEdit(null); setSaid('Nothing was changed.'); return; }
    return send('PUT', '/elements/' + encodeURIComponent(edit.opened.guid), Object.assign({ version: edit.opened.version }, changed),
                'Couldn\u2019t save', 'Saved.', false);
  }
  // After a refused change the list may be another one by now, so it is read again.
  function stop() { order = null; if (problem) read(); setEdit(null); setOrder(null); setProblem(''); }
  function move(at, by) {
    setOrder(function(was) { var now = was.slice(), one = now.splice(at, 1)[0]; now.splice(at + by, 0, one); return now; });
  }

  if (readErr && !data) return React.createElement('div', { style: { marginBottom: 16 } }, _feedbackProblem(readErr),
    React.createElement('button', { type: 'button', className: 'btn-sm', onClick: function() { read(); } }, 'Try again'));
  if (!data) return React.createElement('div', { style: { fontSize: 12, color: 'var(--dim)', marginBottom: 16 } }, 'Loading the entries\u2026');

  var list = data.list, entries = data.entries, seen = entries.map(function(e) { return e.guid; });
  if (order) entries = order.map(function(g) { return data.entries.find(function(e) { return e.guid === g; }); });
  var anyEdit = !order && entries.some(function(e) { return e.canEdit; });
  var types = entries.some(function(e) { return e.forType; });
  var free = !edit && !order;
  var cell = { padding: '4px 8px', borderBottom: '1px solid var(--border)', textAlign: 'left', verticalAlign: 'top', overflowWrap: 'anywhere' };
  function th(words) { return React.createElement('th', { key: words, style: Object.assign({}, cell, { fontSize: 11, color: 'var(--dim)' }) }, words); }
  function td(key, child) { return React.createElement('td', { key: key, style: cell }, child); }
  function button(words, onClick, more) { return React.createElement('button', Object.assign({ type: 'button', className: 'btn-sm', onClick: onClick }, more), words); }

  return React.createElement('div', { style: { marginBottom: 20 } },
    React.createElement('div', { style: { display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', marginBottom: 6 } },
      React.createElement('span', { style: { fontWeight: 600, fontSize: 13 } }, (property ? 'Values' : 'Entries') + ' (' + entries.length + ')'),
      !property && React.createElement('span', { style: { fontSize: 11, color: 'var(--dim)' } }, 'List: ' + rdStatusName(list.contentStatus)),
      list.source && React.createElement('span', { style: { fontSize: 11, color: 'var(--dim)' } }, list.source + (anyEdit ? '. Your own values can be changed.' : '. View only.')),
      free && data.canAdd && button(property ? 'Add value' : 'Add entry', function() { open('new'); }),
      !property && data.note && React.createElement('span', { role: 'note', style: { fontSize: 12 } }, data.note),
      free && data.canOrder && button('Change order', function() { setProblem(''); setSaid(''); setOrder(seen); }),
      free && list.canEdit && button('Edit list', function() { open('list', list); })),
    list.retired && list.retiredReason && React.createElement('div', { style: { fontSize: 12, marginBottom: 6 } }, 'Deprecated: ' + list.retiredReason),
    said && React.createElement('div', { role: 'status', style: { fontSize: 12, color: 'var(--dim)', marginBottom: 6 } }, said),
    property && data.note && React.createElement('div', { style: { fontSize: 12, color: 'var(--dim)', marginBottom: 6 } }, data.note),
    readErr && _feedbackProblem(readErr),
    edit && rdForm(edit.kind, edit.form, function(one) { setEdit(function(was) { return Object.assign({}, was, { form: Object.assign({}, was.form, one) }); }); },
                   data.statuses, edit.opened, busy, problem, save, stop, !!property,
                   entries.every(function(e) { return e.linkOrdinal != null || e.ordinal != null; })),
    order && React.createElement('div', { style: { display: 'flex', gap: 8, alignItems: 'center', marginBottom: 6 } },
      button(busy ? 'Saving\u2026' : 'Save order', function() {
        send('PUT', '/lists/' + encodeURIComponent(data.list.guid) + '/order', { seen: seen, wanted: order }, 'Couldn\u2019t save the order', 'The new order is saved.', true);
      }, { disabled: busy || order.join() === seen.join() }),
      button('Cancel', stop, { disabled: busy })),
    order && _feedbackProblem(problem),
    entries.length === 0
      ? React.createElement('div', { style: { fontSize: 12, color: 'var(--dim)' } }, property ? 'This property has no values yet.' : 'This list has no entries yet.')
      : React.createElement('div', { style: { overflowX: 'auto' } },
          React.createElement('table', { style: { width: '100%', borderCollapse: 'collapse', fontSize: 12 } },
            React.createElement('thead', null, React.createElement('tr', null,
              ['Value', 'Name', 'Description'].concat(types ? ['For type'] : []).concat(['Status']).concat(order ? ['Move'] : anyEdit ? ['Change'] : []).map(th))),
            React.createElement('tbody', null, entries.map(function(e, at) {
              var name = e.displayName || e.preferredValue;
              return React.createElement('tr', { key: e.guid },
                td('v', e.preferredValue), td('n', name + (e.isDefault ? ' (default)' : '')), td('d', e.description), types && td('t', e.forType || 'Every type'),
                td('s', [rdStatusName(e.contentStatus),
                  e.retiredReason && React.createElement('div', { key: 'why', style: { color: 'var(--dim)' } }, e.retiredReason),
                  e.source && e.source !== list.source && React.createElement('div', { key: 'from', style: { color: 'var(--dim)' } }, e.source)]),
                order && td('m', [
                  button('\u2191', function() { move(at, -1); }, { key: 'up', disabled: busy || at === 0, 'aria-label': 'Move ' + name + ' up' }),
                  button('\u2193', function() { move(at, 1); }, { key: 'down', disabled: busy || at === entries.length - 1, 'aria-label': 'Move ' + name + ' down' })]),
                anyEdit && td('c', e.canEdit && button('Edit', function() { open('entry', e); }, { disabled: busy || !!edit, 'aria-label': 'Edit ' + name })));
            })))));
}

// Goes in a row that wraps (display: flex, flexWrap: wrap), so that the form can be as wide as the row.
function ReferenceDataNewList({ onCreated, children }) {
  var creds = _useFeedbackCreds();
  var _c = React.useState(false), can = _c[0],     setCan = _c[1];
  var _f = React.useState(null),  form = _f[0],    setForm = _f[1];
  var _b = React.useState(false), busy = _b[0],    setBusy = _b[1];
  var _p = React.useState(''),    problem = _p[0], setProblem = _p[1];
  React.useEffect(function() {
    var cancelled = false;
    setCan(false);
    _feedbackJson(RD_API + '/access', creds, undefined, 'Couldn\u2019t ask')
      .then(function(d) { if (!cancelled) setCan(!!d.canCreate); }).catch(function() {});       // unknown: no button
    return function() { cancelled = true; };
  }, [creds && creds.token]);
  if (!can) return children || null;
  if (!form) return React.createElement('div', { style: { display: 'flex', gap: 6 } },
    React.createElement('button', { type: 'button', className: 'btn-sm', onClick: function() { setForm({ displayName: '', description: '' }); setProblem(''); } }, '+ New list'),
    children);
  function create() {
    setBusy(true); setProblem('');
    rdSend('POST', '/lists', creds, form, 'Couldn\u2019t create the list')
      .then(function(d) { setForm(null); onCreated(d.list.guid); })
      .catch(function(e) { setProblem(e.message); })
      .finally(function() { setBusy(false); });
  }
  return React.createElement(React.Fragment, null, children, React.createElement('div', { role: 'group', 'aria-label': 'New list', style: { flex: '1 0 100%' } },
    rdLabel('Name of the new list', React.createElement('input', { type: 'text', value: form.displayName, disabled: busy, style: RD_FIELD,
      onChange: function(e) { setForm({ displayName: e.target.value, description: form.description }); } }), 'It can be changed later.'),
    rdLabel('Description', React.createElement('textarea', { rows: 2, value: form.description, disabled: busy, style: RD_FIELD,
      onChange: function(e) { setForm({ displayName: form.displayName, description: e.target.value }); } })),
    React.createElement('div', { style: { display: 'flex', gap: 8 } },
      React.createElement('button', { type: 'button', className: 'btn-sm', disabled: busy || !form.displayName.trim(), onClick: create }, busy ? 'Creating\u2026' : 'Create list'),
      React.createElement('button', { type: 'button', className: 'btn-sm', disabled: busy, onClick: function() { setForm(null); } }, 'Cancel')),
    _feedbackProblem(problem)));
}

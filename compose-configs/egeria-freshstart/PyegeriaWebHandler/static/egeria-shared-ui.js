/* SPDX-License-Identifier: Apache-2.0
 * Copyright Contributors to the ODPi Egeria project.
 *
 * egeria-shared-ui.js — shared presentational components used by both SPAs
 * (Egeria Explorer + Tech Catalog). Loaded via <script> AFTER React/ReactDOM and
 * BEFORE each SPA's app script, so these are plain globals referenced by name.
 * Scope: robust clipboard + the mermaid diagram family + useResizable +
 *        markdown renderer + glossary tree + Egeria Feedback widgets +
 *        relationship- and classification-purpose metadata, hooks, badges
 *        and grouping helpers.
 * Depends on host globals: React, window.EgeriaDiagrams (static/egeria-diagrams.js); CSS: .mermaid-wrap;
 * CSS vars: --accent --border --panel --muted --dim --md-code-bg.
 * Feedback widgets act as the person signed in, from CredContext (/api/egeria-feedback/*).
 * Extracted verbatim from type-explorer.html (canonical) — keep in sync there.
 */

/* The Egeria password is never kept in browser storage. Older pages stored it in localStorage
 * 'egeria-creds' alongside the platform URL, view server and user ID; remove it, keeping the rest,
 * on every page that loads this file. */
(function removeStoredEgeriaPassword() {
  try {
    var s = localStorage.getItem('egeria-creds');
    if (!s) return;
    var c = JSON.parse(s);
    if (c && typeof c === 'object' && Object.prototype.hasOwnProperty.call(c, 'password')) {
      localStorage.setItem('egeria-creds', JSON.stringify({ url: c.url || '', server: c.server || '', userId: c.userId || '' }));
    }
  } catch (e) {}
})();

var _MERMAID_FIELD_LABELS = {
  mermaidGraph:                          'Context Diagram',
  iscImplementationMermaidGraph:         'ISC Implementation Graph',
  iscDataMeshMermaidGraph:               'ISC Data Mesh Graph',
  iscSystemFabricMermaidGraph:           'ISC System Fabric Graph',
  iscDataFabricMermaidGraph:             'ISC Data Fabric Graph',
  iscDataMappingMermaidGraph:            'ISC Data Mapping Graph',
  informationSupplyChainMermaidGraph:    'Supply Chain Graph',
  edgeMermaidGraph:                      'Asset Edge Graph',
  anchorMermaidGraph:                    'Anchored Graph',
  specificationMermaidGraph:             'Specification Graph',
  solutionBlueprintMermaidGraph:         'Blueprint Graph',
  solutionSubcomponentMermaidGraph:      'Subcomponent Graph',
  actionMermaidGraph:                    'Action Graph',
  activityMermaidGraph:                  'Activity Graph',
  localLineageGraph:                     'Local Lineage',
  fieldLevelLineageGraph:                'Field-Level Lineage',
  governanceActionProcessMermaidGraph:   'Governance Action Process',
  organizationTreeMermaidGraph:          'Organization Tree',
  collectionMermaidMindMap:              'Collection Mind Map',
  zoneProfileMermaidPieChart:            'Zone Profile',
  zoneProfileAnchoredMermaidPieChart:    'Zone Anchored Profile',
  zoneProfileAllMermaidPieChart:         'Zone All Assets',
  zoneProfileAllPieChart:                'Zone All Assets',
  userAccountTypeProfileMermaidPieChart: 'Account Type Profile',
  userAccountStatusProfileMermaidPieChart: 'Account Status',
  userAccountStatusMermaidPieChart:      'Account Status',
  rootHierarchyMermaidGraph:             'Root Hierarchy',
  fullLineageMermaidGraph:               'Full Lineage',
};

var _MERMAID_SECTION_FIELDS = new Set(['mermaidGraph', 'anchorMermaidGraph']);

function _execCopyFallback(text) {
  try {
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.setAttribute('readonly', '');
    ta.style.position = 'fixed';
    ta.style.top = '-9999px';
    ta.style.left = '-9999px';
    document.body.appendChild(ta);
    ta.select();
    ta.setSelectionRange(0, ta.value.length);
    var ok = document.execCommand('copy');
    document.body.removeChild(ta);
    return ok;
  } catch (e) { return false; }
}

function copyToClipboard(text) {
  if (navigator.clipboard && window.isSecureContext) {
    return navigator.clipboard.writeText(text)
      .then(function() { return true; })
      .catch(function() { return _execCopyFallback(text); });
  }
  return Promise.resolve(_execCopyFallback(text));
}

function _isMermaidKey(k) {
  var kl = k.toLowerCase();
  return kl.indexOf('mermaid') !== -1 || /(?:graph|mindmap|piechart|chart)$/i.test(k);
}

/* Display order for a set of diagram keys: the context graph first, then Action, then Activity (Egeria 6.3
 * moved those relationships out of mermaidGraph into their own graphs), then the rest alphabetically by
 * label. Keep in step with graph_keys.order_graph_keys in the server. */
var _GRAPH_PREFERRED_ORDER = ['mermaidgraph', 'actionmermaidgraph', 'activitymermaidgraph'];
function _graphKeysOrdered(keys) {
  return keys.slice().sort(function(a, b) {
    var ra = _GRAPH_PREFERRED_ORDER.indexOf(a.toLowerCase()), rb = _GRAPH_PREFERRED_ORDER.indexOf(b.toLowerCase());
    ra = ra < 0 ? _GRAPH_PREFERRED_ORDER.length : ra; rb = rb < 0 ? _GRAPH_PREFERRED_ORDER.length : rb;
    if (ra !== rb) return ra - rb;
    var la = _mermaidLabel(a).toLowerCase(), lb = _mermaidLabel(b).toLowerCase();
    return la < lb ? -1 : la > lb ? 1 : 0;
  });
}

function _mermaidLabel(k) {
  return _MERMAID_FIELD_LABELS[k]
    || k.replace(/Mermaid/g, '').replace(/([a-z0-9])([A-Z])/g, '$1 $2').replace(/\s+/g, ' ').trim()
        .replace(/^./, function(c) { return c.toUpperCase(); });
}

/* ── Diagram pop-up viewer (pan + zoom) ───────────────────────────────────────
 *   openDiagramViewer(svgMarkup, title, opts)   opts: { dark: bool }
 * Full-window overlay for any rendered SVG (Mermaid, Vega exports, ...).
 *   drag = pan · wheel / pinch = zoom at the pointer · double-click = fit
 *   + / − / 0 (fit) / 1 (100%) keys · Esc closes
 * Plain DOM, no React, so non-React pages can call it too.
 * diagramExpandButton(getSvg, title, opts) builds the matching "⤢ Expand" button. */
function openDiagramViewer(svgMarkup, title, opts) {
  if (!svgMarkup) return;
  opts = opts || {};
  var old = document.getElementById('egeria-diagram-viewer');
  if (old) old.remove();

  var overlay = document.createElement('div');
  overlay.id = 'egeria-diagram-viewer';
  overlay.setAttribute('role', 'dialog');
  overlay.setAttribute('aria-label', title || 'Diagram');
  overlay.style.cssText = 'position:fixed;inset:0;z-index:100000;display:flex;flex-direction:column;background:rgba(6,10,18,.94);font-family:inherit;';

  var bar = document.createElement('div');
  bar.style.cssText = 'display:flex;align-items:center;gap:6px;padding:8px 12px;color:#e2e8f0;font-size:13px;flex:0 0 auto;';
  var ttl = document.createElement('div');
  ttl.textContent = title || 'Diagram';
  ttl.style.cssText = 'font-weight:600;margin-right:auto;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;';
  var hint = document.createElement('div');
  hint.textContent = 'drag to pan · scroll to zoom · double-click to fit';
  hint.style.cssText = 'font-size:11px;opacity:.6;margin-right:10px;white-space:nowrap;';
  var pct = document.createElement('div');
  pct.style.cssText = 'min-width:44px;text-align:right;font-size:11px;opacity:.8;font-variant-numeric:tabular-nums;';
  function btn(label, tip, fn) {
    var b = document.createElement('button');
    b.type = 'button'; b.textContent = label; b.title = tip;
    b.style.cssText = 'min-width:30px;font-size:13px;padding:3px 9px;border-radius:4px;border:1px solid #334155;background:#0f172a;color:#e2e8f0;cursor:pointer;';
    b.addEventListener('click', fn);
    return b;
  }
  bar.appendChild(ttl); bar.appendChild(hint); bar.appendChild(pct);

  var stage = document.createElement('div');
  stage.style.cssText = 'position:relative;flex:1 1 auto;overflow:hidden;cursor:grab;touch-action:none;margin:0 12px 12px;border-radius:6px;background:' + (opts.dark ? '#0b111c' : '#ffffff') + ';';
  var content = document.createElement('div');
  content.style.cssText = 'position:absolute;left:0;top:0;transform-origin:0 0;will-change:transform;';
  content.innerHTML = svgMarkup;
  stage.appendChild(content);

  // Give the SVG a fixed natural size: Mermaid emits width="100%" plus a
  // max-width style, which would pin it to the stage width and defeat zoom.
  var svg = content.querySelector('svg');
  var natW = 800, natH = 600;
  if (svg) {
    var vb = (svg.getAttribute('viewBox') || '').split(/[\s,]+/).map(Number);
    if (vb.length === 4 && vb[2] > 0 && vb[3] > 0) { natW = vb[2]; natH = vb[3]; }
    else {
      var bb = svg.getBoundingClientRect();
      if (bb.width > 0 && bb.height > 0) { natW = bb.width; natH = bb.height; }
    }
    svg.style.maxWidth = 'none';
    svg.removeAttribute('width'); svg.removeAttribute('height');
    svg.setAttribute('width', natW); svg.setAttribute('height', natH);
  }

  var s = { k: 1, x: 0, y: 0 };
  var K_MIN = 0.02, K_MAX = 40;
  function apply() {
    content.style.transform = 'translate(' + s.x + 'px,' + s.y + 'px) scale(' + s.k + ')';
    pct.textContent = Math.round(s.k * 100) + '%';
  }
  function fit() {
    var w = stage.clientWidth, h = stage.clientHeight;
    var k = Math.min(w / natW, h / natH) * 0.95;
    s.k = Math.max(K_MIN, Math.min(k, 3));
    s.x = (w - natW * s.k) / 2; s.y = (h - natH * s.k) / 2;
    apply();
  }
  function zoomAt(factor, cx, cy) {
    var k2 = Math.max(K_MIN, Math.min(K_MAX, s.k * factor));
    var f = k2 / s.k;
    s.x = cx - (cx - s.x) * f; s.y = cy - (cy - s.y) * f; s.k = k2;
    apply();
  }
  function zoomCentre(factor) { zoomAt(factor, stage.clientWidth / 2, stage.clientHeight / 2); }
  function actual() {
    var cx = stage.clientWidth / 2, cy = stage.clientHeight / 2;
    zoomAt(1 / s.k, cx, cy);
  }

  bar.appendChild(btn('−', 'Zoom out (-)', function() { zoomCentre(1 / 1.3); }));
  bar.appendChild(btn('+', 'Zoom in (+)', function() { zoomCentre(1.3); }));
  bar.appendChild(btn('Fit', 'Fit to window (0)', fit));
  bar.appendChild(btn('100%', 'Actual size (1)', actual));
  var closeBtn = btn('✕ Close', 'Close (Esc)', close);
  closeBtn.style.marginLeft = '8px';
  bar.appendChild(closeBtn);

  stage.addEventListener('wheel', function(e) {
    e.preventDefault();
    var r = stage.getBoundingClientRect();
    var d = e.deltaMode === 1 ? e.deltaY * 16 : e.deltaY;
    zoomAt(Math.exp(-d * (e.ctrlKey ? 0.01 : 0.0015)), e.clientX - r.left, e.clientY - r.top);
  }, { passive: false });

  var drag = null;
  stage.addEventListener('pointerdown', function(e) {
    if (e.button !== 0) return;
    drag = { x: e.clientX, y: e.clientY, ox: s.x, oy: s.y };
    stage.setPointerCapture(e.pointerId);
    stage.style.cursor = 'grabbing';
  });
  stage.addEventListener('pointermove', function(e) {
    if (!drag) return;
    s.x = drag.ox + (e.clientX - drag.x); s.y = drag.oy + (e.clientY - drag.y);
    apply();
  });
  function endDrag() { drag = null; stage.style.cursor = 'grab'; }
  stage.addEventListener('pointerup', endDrag);
  stage.addEventListener('pointercancel', endDrag);
  stage.addEventListener('dblclick', fit);

  function onKey(e) {
    if (e.key === 'Escape') { e.preventDefault(); close(); }
    else if (e.key === '+' || e.key === '=') zoomCentre(1.3);
    else if (e.key === '-' || e.key === '_') zoomCentre(1 / 1.3);
    else if (e.key === '0') fit();
    else if (e.key === '1') actual();
  }
  function onResize() { fit(); }
  function close() {
    document.removeEventListener('keydown', onKey, true);
    window.removeEventListener('resize', onResize);
    overlay.remove();
    if (prevFocus && prevFocus.focus) { try { prevFocus.focus(); } catch (e) {} }
  }
  var prevFocus = document.activeElement;
  document.addEventListener('keydown', onKey, true);
  window.addEventListener('resize', onResize);

  overlay.appendChild(bar); overlay.appendChild(stage);
  document.body.appendChild(overlay);
  fit();
  closeBtn.focus();
}

/* Small "⤢ Expand" button; getSvg() is called on click (diagrams render async). */
function diagramExpandButton(getSvg, title, opts) {
  var b = document.createElement('button');
  b.type = 'button';
  b.textContent = '⤢ Expand';
  b.title = 'Open larger, with pan and zoom';
  b.style.cssText = 'font-size:10px;padding:2px 8px;border-radius:4px;border:1px solid var(--border);background:var(--panel);color:var(--accent);cursor:pointer;opacity:.9;';
  b.addEventListener('click', function(e) {
    e.stopPropagation();
    openDiagramViewer(getSvg(), title, opts);
  });
  return b;
}

// Egeria's diagrams are drawn by EgeriaDiagrams (static/egeria-diagrams.js): Pele, with Kroki as the backup.

function MermaidDiagram({ code, label }) {
  const ref = React.useRef(null);
  const [errMsg, setErrMsg] = React.useState('');
  const [copyState, setCopyState] = React.useState('');  // '' | 'ok' | 'fail'

  var [note, setNote] = React.useState('');
  React.useEffect(function() {
    if (!code) return;
    var cancelled = false;
    setErrMsg('');
    setNote('');
    if (ref.current) ref.current.innerHTML = '';
    if (!window.EgeriaDiagrams) { setErrMsg('static/egeria-diagrams.js is not loaded'); return; }
    window.EgeriaDiagrams.render(code, { theme: 'default' }).then(function(result) {
      if (cancelled) return;
      if (ref.current) ref.current.innerHTML = result.svg || '';
      setNote(result.note || '');
    }).catch(function(err) {
      if (cancelled) return;
      console.warn('Diagram render failed:', err);
      setErrMsg(String(err && err.message || err));
    });
    return function() { cancelled = true; };
  }, [code]);

  var copyBtn = code && React.createElement('button', {
    onClick: function(e) {
      e.stopPropagation();
      Promise.resolve(copyToClipboard(code)).then(function(ok) {
        setCopyState(ok ? 'ok' : 'fail');
        setTimeout(function() { setCopyState(''); }, 2000);
      });
    },
    title: copyState === 'fail' ? 'Copy needs https:// or localhost' : 'Copy Mermaid source to clipboard',
    style: { fontSize: 10, padding: '2px 8px',
             borderRadius: 4, border: '1px solid var(--border)', background: 'var(--panel)',
             color: copyState === 'ok' ? '#34d399' : copyState === 'fail' ? '#f87171' : 'var(--accent)', cursor: 'pointer', opacity: 0.9 }
  }, copyState === 'ok' ? '✓ Copied' : copyState === 'fail' ? '✕ Copy failed' : '⧉ Copy source');

  var expandBtn = code && !errMsg && React.createElement('button', {
    onClick: function(e) {
      e.stopPropagation();
      if (ref.current) openDiagramViewer(ref.current.innerHTML, label || 'Diagram');
    },
    title: 'Open larger, with pan and zoom',
    style: { fontSize: 10, padding: '2px 8px', borderRadius: 4, border: '1px solid var(--border)',
             background: 'var(--panel)', color: 'var(--accent)', cursor: 'pointer', opacity: 0.9 }
  }, '⤢ Expand');
  var diagBtns = code && React.createElement('div', {
    style: { position: 'absolute', top: 4, right: 4, zIndex: 2, display: 'flex', gap: 4 }
  }, expandBtn, copyBtn);

  return React.createElement('div', { style: { position: 'relative' } },
    diagBtns,
    errMsg
      ? React.createElement('div', null,
          React.createElement('div', { style: { fontSize: 11, color: '#f87171', padding: '4px 0 6px' } }, '⚠ ' + errMsg),
          React.createElement('pre', { style: { fontSize: 11, color: 'var(--muted)', background: 'rgba(255,255,255,.04)', padding: '8px 12px', borderRadius: 4, overflowX: 'auto', whiteSpace: 'pre-wrap', margin: 0, border: '1px solid var(--border)' } }, code)
        )
      : React.createElement('div', { ref: ref, className: 'mermaid-wrap' }),
    note && React.createElement('div', { style: { fontSize: 11, color: 'var(--muted)', padding: '2px 0' } }, note)
  );
}

function DiagramPanelFromData({ code, label }) {
  const [visible, setVisible] = React.useState(false);
  if (!code) return null;
  var btnStyle = { fontSize: 12, padding: '3px 10px', borderRadius: 4, border: '1px solid var(--border)', background: 'rgba(96,165,250,.08)', color: 'var(--accent)', cursor: 'pointer' };
  return React.createElement('div', { style: { margin: '4px 0' } },
    React.createElement('button', { onClick: function() { setVisible(function(v) { return !v; }); }, style: btnStyle },
      visible ? ('▦ Hide ' + label) : ('▦ Show ' + label)
    ),
    visible && React.createElement(MermaidDiagram, { code: code })
  );
}

/* GraphTabs — ONE compact chip bar for all the diagrams an element carries, instead of a stack of
 * "Show X" buttons. graphs: { key: mermaidCode }. Nothing renders until a chip is chosen (a big diagram is
 * costly); choosing the open chip again hides it. Only the chosen diagram is mounted. `extra` is a list of
 * { key, label, load } for diagrams fetched on demand (the chip loads them, then shows them). */
function GraphTabs({ graphs, extra, initial }) {
  var _a = React.useState(initial || null), active = _a[0], setActive = _a[1];
  var _l = React.useState({}), loaded = _l[0], setLoaded = _l[1];        // extra key -> { state, code }
  var items = _graphKeysOrdered(Object.keys(graphs || {})).map(function(k) {
    return { key: k, label: _mermaidLabel(k), code: graphs[k] };
  }).concat((extra || []).map(function(x) { return { key: x.key, label: x.label, load: x.load }; }));
  if (items.length === 0) return null;
  var current = items.filter(function(it) { return it.key === active; })[0];
  var chipStyle = function(on) { return { fontSize: 12, padding: '3px 10px', borderRadius: 4, cursor: 'pointer',
    border: '1px solid ' + (on ? 'var(--accent)' : 'var(--border)'),
    background: on ? 'rgba(96,165,250,.22)' : 'rgba(96,165,250,.08)', color: 'var(--accent)', fontWeight: on ? 600 : 400 }; };
  function choose(it) {
    if (active === it.key) { setActive(null); return; }
    setActive(it.key);
    if (it.load && !loaded[it.key]) {
      setLoaded(function(m) { var n = Object.assign({}, m); n[it.key] = { state: 'loading' }; return n; });
      Promise.resolve(it.load()).then(function(code) {
        setLoaded(function(m) { var n = Object.assign({}, m); n[it.key] = { state: 'done', code: code || '' }; return n; });
      }).catch(function() {
        setLoaded(function(m) { var n = Object.assign({}, m); n[it.key] = { state: 'done', code: '' }; return n; });
      });
    }
  }
  var code = current && (current.load ? (loaded[current.key] && loaded[current.key].code) : current.code);
  var state = current && current.load ? (loaded[current.key] && loaded[current.key].state) : 'done';
  return React.createElement('div', { style: { margin: '8px 0' } },
    React.createElement('div', { role: 'tablist', 'aria-label': 'Diagrams', style: { display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center' } },
      React.createElement('span', { style: { fontSize: 11, color: 'var(--dim)', marginRight: 2 } }, '▦ Diagrams'),
      items.map(function(it) {
        return React.createElement('button', { key: it.key, role: 'tab', 'aria-selected': active === it.key, onClick: function() { choose(it); }, style: chipStyle(active === it.key) }, it.label);
      })),
    current && state === 'loading' && React.createElement('div', { style: { fontSize: 11, color: 'var(--dim)', padding: '6px 0' } }, 'Loading diagram…'),
    current && state === 'done' && !code && React.createElement('div', { style: { fontSize: 11, color: 'var(--dim)', padding: '4px 0' } }, 'No diagram available for this element.'),
    current && state === 'done' && code && React.createElement('div', { style: { marginTop: 6 } },
      React.createElement(MermaidDiagram, { key: current.key, code: code, label: current.label }))
  );
}

function AvailableMermaidDiagrams({ data, skip }) {
  if (!data) return null;
  var skipSet = skip || _MERMAID_SECTION_FIELDS;
  var graphs = {};
  Object.keys(data).forEach(function(k) {
    if (skipSet.has(k)) return;
    var code = data[k];
    if (typeof code !== 'string' || !code.trim() || code.toLowerCase().indexOf('no ') === 0) return;
    if (!_isMermaidKey(k)) return;
    graphs[k] = code;
  });
  return React.createElement(GraphTabs, { graphs: graphs });
}

/* Drag-to-resize width for a pane (paired with ResizeDivider / .col-divider).
 *   useResizable(initialPx, min, max, opts)
 * min defaults to 100. max defaults to the window width minus 200px, checked
 * on every drag, so a pane is never capped at a fixed size on a wide screen.
 * opts: a string key, or { key, fromRight }.
 *   key       — remember the width in localStorage ("egeria-pane-width:<page>:<key>")
 *               and restore it on the next visit. Every pane should have one.
 *   fromRight — the pane sits to the right of its divider (dragging left widens it).
 * Owner rule: every column / pane width is user-resizable. */
function useResizable(initialPx, min, max, opts) {
  min = (min === undefined || min === null) ? 100 : min;
  if (typeof opts === 'string') opts = { key: opts };
  opts = opts || {};
  var storageKey = opts.key ? 'egeria-pane-width:' + location.pathname + ':' + opts.key : null;
  function maxNow() {
    var winMax = Math.max(min, window.innerWidth - 200);
    return (max === undefined || max === null) ? winMax : Math.min(max, winMax);
  }
  const [width, setWidth] = React.useState(function() {
    if (storageKey) {
      try {
        var saved = parseInt(localStorage.getItem(storageKey), 10);
        if (saved > 0) return Math.max(min, Math.min(maxNow(), saved));
      } catch (e) {}
    }
    return initialPx;
  });
  const widthRef = React.useRef(width);
  widthRef.current = width;
  const onMouseDown = React.useCallback(function(e) {
    e.preventDefault();
    var startX = e.clientX;
    var startW = widthRef.current;
    function onMove(mv) {
      var d = mv.clientX - startX;
      setWidth(Math.max(min, Math.min(maxNow(), opts.fromRight ? startW - d : startW + d)));
    }
    function onUp() {
      document.removeEventListener('mousemove', onMove);
      document.removeEventListener('mouseup', onUp);
      document.body.style.userSelect = '';
      if (storageKey) { try { localStorage.setItem(storageKey, String(Math.round(widthRef.current))); } catch (err) {} }
    }
    document.body.style.userSelect = 'none';
    document.addEventListener('mousemove', onMove);
    document.addEventListener('mouseup', onUp);
  }, [min, max, storageKey, opts.fromRight]);
  return [width, onMouseDown];
}

// Per-column sibling of useResizable, for drag-to-resize <table> columns (e.g.
// report/DictResultView output). Keyed by column key rather than a single
// scalar so an arbitrary number of columns can be resized independently.
// initialWidths: { [colKey]: px }. Returns [widths, onColMouseDown(colKey)] —
// call onColMouseDown(key) from a column's resize-handle onMouseDown.
function useResizableColumns(initialWidths, min, max) {
  min = (min === undefined) ? 60 : min;
  max = (max === undefined) ? 800 : max;
  const [widths, setWidths] = React.useState(initialWidths);
  const widthsRef = React.useRef(widths);
  widthsRef.current = widths;
  const onColMouseDown = React.useCallback(function(colKey) {
    return function(e) {
      e.preventDefault();
      e.stopPropagation();
      var startX = e.clientX;
      var startW = widthsRef.current[colKey];
      // No stored width yet (first drag on this column) — fall back to the <th>'s
      // actual rendered width so the drag starts from where the column visually is,
      // instead of leaving startW undefined (undefined + delta = NaN, which React
      // silently drops as an invalid style.width — the handle would then appear to
      // do nothing at all).
      if (startW === undefined || startW === null) {
        var thEl = e.currentTarget && e.currentTarget.parentElement;
        startW = thEl ? thEl.offsetWidth : 150;
      }
      function onMove(mv) {
        var next = Math.max(min, Math.min(max, startW + mv.clientX - startX));
        setWidths(function(prev) { return Object.assign({}, prev, { [colKey]: next }); });
      }
      function onUp() {
        document.removeEventListener('mousemove', onMove);
        document.removeEventListener('mouseup', onUp);
      }
      document.addEventListener('mousemove', onMove);
      document.addEventListener('mouseup', onUp);
    };
  }, [min, max]);
  return [widths, onColMouseDown];
}

// Thin drag handle for a resizable <th> — absolutely positioned strip on the
// column's right edge, cursor: col-resize. Same visual language as
// ResizeDivider below, but sized/positioned to sit inline inside a <th>
// rather than as a sibling flex divider.
function ColResizeHandle({ onMouseDown }) {
  return React.createElement('div', {
    onMouseDown: onMouseDown,
    style: {
      position: 'absolute', top: 0, right: 0, bottom: 0, width: 6,
      cursor: 'col-resize', userSelect: 'none', zIndex: 1,
    },
  });
}

/* ── Glossary tree (shared by Egeria Explorer + Tech Catalog) ────────────────
 * One twistie-tree implementation for both SPAs. GlossaryTreeNode lazy-loads
 * its child folders + terms via the injected fetchJson(path) -> Promise<json>,
 * via the injected fetchJson(path) wrapper (both SPAs now use the shared
 * token-aware egeriaFetch). onSelect(obj, isFolder) fires on row click.
 * Depends on host CSS classes .tree-item / .badge / .type-name and CSS vars
 * --accent --muted --dim. */
function GlossaryTermRow({ term, depth, selected, onSelect, selection }) {
  return React.createElement("div", {
    className: "tree-item" + (selected === term.guid ? " sel" : ""),
    style: { paddingLeft: 8 + depth * 16 },
    onClick: function() { onSelect(term, false); }, title: term.qualifiedName || term.guid,
  },
    selection && term.guid && React.createElement("input", {
      type: "checkbox", checked: selection.isSelected(term.guid), style: { flexShrink: 0, cursor: 'pointer' },
      onClick: function(e) { e.stopPropagation(); },
      onChange: function() { selection.toggle({ guid: term.guid, displayName: term.displayName, typeName: term.typeName }); },
    }),
    React.createElement("span", { style: { width: 14, display: 'inline-block', flexShrink: 0 } }),
    React.createElement("div", { style: { flex: 1, minWidth: 0 } },
      React.createElement("div", { className: "type-name" }, term.displayName || term.qualifiedName || term.guid),
      term.qualifiedName && React.createElement("div", { style: { fontSize: 10, color: 'var(--dim)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' } }, term.qualifiedName)
    ),
    term.isTemplateSubstitute && React.createElement("span", { className: "badge", style: { fontSize: 9, background: 'rgba(245,158,11,.12)', color: '#fbbf24', border: '0.5px solid rgba(245,158,11,.35)', flexShrink: 0 } }, "template")
  );
}

// A folder node in the glossary tree — expanding the twistie lazily loads its
// child folders + terms (consistent with the Collections / Digital Products trees).
function GlossaryTreeNode({ folder, depth, selected, onSelect, showTemplates, fetchJson, selection }) {
  const [expanded, setExpanded] = React.useState(false);
  const [children, setChildren] = React.useState(null); // null = unfetched; {folders, terms}
  const [loading, setLoading] = React.useState(false);
  function toggle() {
    var next = !expanded;
    setExpanded(next);
    if (next && children === null && !loading) {
      setLoading(true);
      Promise.all([
        Promise.resolve(fetchJson('/api/glossary/' + encodeURIComponent(folder.guid) + '/folders')).catch(function() { return {}; }),
        Promise.resolve(fetchJson('/api/glossary/' + encodeURIComponent(folder.guid) + '/terms')).catch(function() { return {}; }),
      ]).then(function(res) { setChildren({ folders: (res[0] || {}).folders || [], terms: (res[1] || {}).terms || [] }); setLoading(false); })
        .catch(function() { setChildren({ folders: [], terms: [] }); setLoading(false); });
    }
  }
  var pad = 8 + depth * 16;
  var subTerms = children ? (showTemplates ? children.terms : children.terms.filter(function(t) { return !t.isTemplateSubstitute; })) : [];
  return React.createElement(React.Fragment, null,
    React.createElement("div", {
      className: "tree-item" + (selected === folder.guid ? " sel" : ""),
      style: { display: 'flex', alignItems: 'center', gap: 6, paddingLeft: pad, cursor: 'pointer' },
      title: folder.description || folder.qualifiedName,
    },
      React.createElement(FoldTriangle, { open: expanded, onClick: function(e) { e.stopPropagation(); toggle(); }, size: 12, style: { width: 14, textAlign: 'center' } }),
      React.createElement("span", { style: { fontSize: 12, flexShrink: 0 }, onClick: function(e) { e.stopPropagation(); toggle(); } }, "📁"),
      React.createElement("span", { className: "type-name", style: { flex: 1 }, onClick: function() { onSelect(folder, true); } }, folder.displayName || folder.qualifiedName || folder.guid)
    ),
    expanded && loading && React.createElement("div", { style: { paddingLeft: pad + 20, fontSize: 11, color: 'var(--dim)', padding: '2px 0' } }, "Loading…"),
    expanded && children && React.createElement(React.Fragment, null,
      children.folders.map(function(cf) { return React.createElement(GlossaryTreeNode, { key: cf.guid, folder: cf, depth: depth + 1, selected: selected, onSelect: onSelect, showTemplates: showTemplates, fetchJson: fetchJson, selection: selection }); }),
      subTerms.map(function(t) { return React.createElement(GlossaryTermRow, { key: t.guid, term: t, depth: depth + 1, selected: selected, onSelect: onSelect, selection: selection }); })
    )
  );
}

/* ── Markdown renderer (shared by Egeria Explorer + Tech Catalog) ────────────
 * renderMd(text) -> React element(s): splits on fenced ```mermaid blocks
 * (rendering each via the shared MermaidDiagram) and renders the rest as a
 * small markdown subset (headings, bold/italic/code, bullet/numbered lists,
 * GitHub-style tables). Inline-code background uses the --md-code-bg CSS var so
 * it adapts to each host SPA's light/dark theme. Depends on host globals React,
 * MermaidDiagram and CSS vars --accent --border --muted --md-code-bg. */
// pyegeria (6.2.37+) writes <br> inside markdown table cells for a newline in
// a value and between LIST bullets; GFM tables accept it. Cells are escaped
// first, so turn back ONLY the exact escaped forms of <br>, <br/> and <br />
// into a line break -- nothing else is unescaped. Text that spells the entity
// itself ("&lt;br&gt;" in the source) is escaped to "&amp;lt;br&amp;gt;", does
// not match, and stays visible text.
function _mdCellBreaks(s) {
  return s.replace(/&lt;br( ?\/)?&gt;/g, '<br>');
}

function _renderMdHtml(rawText) {
  if (!rawText || !rawText.trim()) return '';
  const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const inlineMarkup = s => s
    .replace(/\*\*\*(.+?)\*\*\*/g, '<strong><em>$1</em></strong>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*([^*\n]+?)\*/g, '<em>$1</em>')
    .replace(/`([^`\n]+)`/g, '<code style="background:var(--md-code-bg);padding:1px 4px;border-radius:3px;font-size:.9em">$1</code>');

  const lines = rawText.split('\n');
  const parts = [];
  let i = 0;
  while (i < lines.length) {
    // Detect markdown table: current line has pipes, next is separator row
    if (i + 1 < lines.length && /^\|.+\|/.test(lines[i]) && /^\|[\s\-:|]+\|/.test(lines[i + 1])) {
      const tlines = [];
      while (i < lines.length && /^\|/.test(lines[i].trim())) { tlines.push(lines[i]); i++; }
      const headers = tlines[0].split('|').slice(1, -1).map(h => h.trim());
      const seps    = tlines[1].split('|').slice(1, -1).map(s => s.trim());
      const aligns  = seps.map(s => s.startsWith(':') && s.endsWith(':') ? 'center' : s.endsWith(':') ? 'right' : 'left');
      const rows    = tlines.slice(2).map(r => r.split('|').slice(1, -1).map(c => c.trim()));
      let t = '<div style="overflow-x:auto;margin:8px 0"><table style="border-collapse:collapse;font-size:12px"><thead><tr>';
      headers.forEach(function(h, j) { t += '<th style="text-align:' + (aligns[j]||'left') + ';padding:5px 8px;border:1px solid var(--border);color:var(--muted);white-space:nowrap">' + _mdCellBreaks(inlineMarkup(esc(h))) + '</th>'; });
      t += '</tr></thead><tbody>';
      rows.forEach(function(row) {
        t += '<tr>';
        headers.forEach(function(_, j) { t += '<td style="text-align:' + (aligns[j]||'left') + ';padding:5px 8px;border:1px solid var(--border)">' + _mdCellBreaks(inlineMarkup(esc(row[j] || ''))) + '</td>'; });
        t += '</tr>';
      });
      t += '</tbody></table></div>';
      parts.push(t);
    } else {
      // Accumulate non-table lines until a table starts
      const nonTable = [];
      while (i < lines.length && !(i + 1 < lines.length && /^\|.+\|/.test(lines[i]) && /^\|[\s\-:|]+\|/.test(lines[i + 1]))) {
        nonTable.push(lines[i]); i++;
      }
      if (nonTable.length > 0) {
        parts.push(inlineMarkup(esc(nonTable.join('\n')))
          .replace(/^### (.+)$/gm, '<b style="font-size:12px;display:block;margin:8px 0 2px;color:var(--accent)">$1</b>')
          .replace(/^## (.+)$/gm,  '<b style="font-size:13px;display:block;margin:10px 0 2px;color:var(--accent)">$1</b>')
          .replace(/^# (.+)$/gm,   '<b style="font-size:14px;display:block;margin:12px 0 4px;color:var(--accent)">$1</b>')
          .replace(/^[-*] (.+)$/gm, '<span style="display:block;padding-left:12px">• $1</span>')
          .replace(/^(\d+)\. (.+)$/gm, '<span style="display:block;padding-left:12px">$1. $2</span>')
          .replace(/\n\n/g, '<br><br>')
          .replace(/\n/g, '<br>'));
      }
    }
  }
  return parts.join('');
}

function renderMd(text) {
  if (!text || !text.trim()) return null;
  // Split on fenced mermaid code blocks
  const segs = [];
  const re = /```mermaid\n([\s\S]*?)```/g;
  let last = 0, m;
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) segs.push({ type: 'md', src: text.slice(last, m.index) });
    segs.push({ type: 'mermaid', code: m[1].trim() });
    last = m.index + m[0].length;
  }
  if (last < text.length) segs.push({ type: 'md', src: text.slice(last) });
  if (segs.length === 0) return null;
  const els = segs.map(function(seg, i) {
    if (seg.type === 'mermaid') return React.createElement(MermaidDiagram, { key: i, code: seg.code });
    const html = _renderMdHtml(seg.src);
    if (!html) return null;
    return React.createElement('div', { key: i, dangerouslySetInnerHTML: { __html: html }, style: { lineHeight: 1.6, wordBreak: 'break-word' } });
  }).filter(Boolean);
  if (els.length === 0) return null;
  if (els.length === 1) return els[0];
  return React.createElement('div', null, ...els);
}

/* ResizeDivider — drag handle for resizable side panes (shared by both SPAs).
 * Uses the .col-divider CSS class (defined identically in both SPAs: a 5px
 * hit area with a 1px ::after line that turns --accent on hover). Pair with
 * useResizable for the width state. */
function ResizeDivider({ onMouseDown }) {
  return React.createElement('div', { className: 'col-divider', onMouseDown: onMouseDown });
}

/* ── Token-aware fetch (shared by Egeria Explorer + Tech Catalog) ────────────
 * egeriaFetch passes url/server as (non-secret) query params and the Egeria
 * bearer token as the X-Egeria-Token header — never user_pwd in the URL.
 * user_id goes in the URL only when there is no token: with a token every
 * handler takes the identity from it (egeria_auth.apply_token, request_identity)
 * and ignores ?user_id=, so sending it only misleads whoever reads the access
 * log (PO-4). Without a token many handlers still read it, so it stays there.
 * On HTTP 401 it refreshes the token once via the callback an App registers in
 * _tokenRefresher.refresh, then retries. Each SPA registers its own refresher.
 * A change is sent only with the person's own sign-in (egeriaChangeCreds). */
var _tokenRefresher = { refresh: null };

/* ── A change needs the person's own Egeria sign-in ───────────────────────────
 * The server refuses one without it (person_sign_in.py); the page doesn't send
 * it. egeriaChangeCreds gives the sign-in to send a change with, or null: the
 * page's own token; else a new one for the person chosen on this page or in
 * this browser; else, where people sign in to the Portal itself, the page's
 * creds as they are, because the Portal adds that sign-in. */
var EGERIA_NOT_SIGNED_IN = "You're not signed in to Egeria. Go to the Portal's home page to sign in or choose who you are, then try again.";

function _changesEgeria(url, opts) {
  var readsSentAsPost = ['/api/report-specs/execute', '/api/report-specs/sync', '/api/insights/search', '/api/rest-apis/refresh'];
  var method = ((opts && opts.method) || 'GET').toUpperCase();
  return method !== 'GET' && method !== 'HEAD' && readsSentAsPost.indexOf(url.split('?')[0]) < 0;
}

function _portalAddsSignIn() {
  return fetch('/api/auth/me').then(function(r) { return r.ok ? r.json() : {}; })
    .then(function(me) { return !!(me.server_managed_auth && me.authenticated); })
    .catch(function() { return false; });
}

function egeriaChangeCreds(creds) {
  if (creds && creds.token) return Promise.resolve(creds);
  var persona = null;
  try { persona = JSON.parse(localStorage.getItem('egeria-persona') || 'null'); } catch (e) {}
  return _portalAddsSignIn().then(function(added) {
    if (added) return creds || {};
    var renew = creds && creds.userId && _tokenRefresher.refresh ? _tokenRefresher.refresh
              : persona && persona.id ? refreshPersonaToken : null;
    if (!renew) return null;
    return Promise.resolve(renew(creds || {})).then(function(c) { return c && c.token ? c : null; });
  }).catch(function() { return null; });
}

function _notSignedInResponse() {
  return new Response(JSON.stringify({ detail: EGERIA_NOT_SIGNED_IN }),
                      { status: 401, headers: { 'Content-Type': 'application/json' } });
}

function egeriaFetch(url, creds, opts) {
  if (_changesEgeria(url, opts) && !(creds && creds.token)) {
    return egeriaChangeCreds(creds).then(function(c) { return c ? _egeriaSend(url, c, opts) : _notSignedInResponse(); });
  }
  return _egeriaSend(url, creds, opts);
}

function _egeriaSend(url, creds, opts) {
  var _isRetry = !!(opts && opts._isRetry);
  var headers = Object.assign({}, (opts && opts.headers) || {});
  var queryUrl = url;
  if (creds) {
    var p = new URLSearchParams();
    if (creds.url)    p.set('url',     creds.url);
    if (creds.server) p.set('server',  creds.server);
    if (creds.userId && !creds.token) p.set('user_id', creds.userId);
    if (creds.token)  headers['X-Egeria-Token'] = creds.token;
    var qs = p.toString();
    if (qs) queryUrl = url + (url.indexOf('?') === -1 ? '?' : '&') + qs;
  }
  if (egeriaForLineageOn()) headers['X-Egeria-For-Lineage'] = 'true';
  var mergedOpts = Object.assign({}, opts || {});
  delete mergedOpts._isRetry;
  mergedOpts.headers = headers;
  return fetch(queryUrl, mergedOpts).then(function(r) {
    if (r.status === 401 && !_isRetry && _tokenRefresher.refresh && creds && creds.userId) {
      return _tokenRefresher.refresh(creds).then(function(newCreds) {
        return egeriaFetch(url, newCreds, Object.assign({}, opts || {}, { _isRetry: true }));
      }).catch(function() { return r; });
    }
    return r;
  });
}

/* ── 401 token refresh for a persona page (PO-41) ─────────────────────────────
 * A page's _tokenRefresher used to POST /api/egeria-token with only {user_id}:
 * the server then signed in as that user with the Portal's own password. That
 * is closed (PO-41): with no password sent, the server never signs in as a
 * caller-named user. So a refresh re-reads the persona's own Egeria login
 * (POST /api/demo/select-persona, the same exchange as page load) and sends
 * its password. It never quietly becomes another user: when there is no
 * persona login for the page's user, or the persona was changed in another
 * tab, it rejects, and egeriaFetch returns the original 401. */
function refreshPersonaToken(oldCreds) {
  var persona = null;
  try { persona = JSON.parse(localStorage.getItem('egeria-persona') || 'null'); } catch (e) {}
  var body = { url: oldCreds.url || '', server: oldCreds.server || '', renew: true };
  var pick = (persona && persona.id)
    ? fetch('/api/demo/select-persona', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                                          body: JSON.stringify({ persona: persona.id }) })
        .then(function(r) { if (!r.ok) throw new Error('persona login ' + r.status); return r.json(); })
    : Promise.resolve(null);
  return pick.then(function(sel) {
    if (sel && sel.egeria_user && sel.egeria_password) {
      if (oldCreds.userId && sel.egeria_user !== oldCreds.userId)
        throw new Error('The persona was changed in another tab: reload this page.');
      body.user_id = sel.egeria_user;
      body.password = sel.egeria_password;
    } else if (oldCreds.userId) {
      throw new Error('No Egeria login to renew for ' + oldCreds.userId + ': reload this page.');
    }
    return fetch('/api/egeria-token', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                                        body: JSON.stringify(body) });
  }).then(function(r) { if (!r.ok) throw new Error('token ' + r.status); return r.json(); })
    .then(function(t) {
      if (!t.token) throw new Error('no token');
      return Object.assign({}, oldCreds, { token: t.token, userId: t.user_id || oldCreds.userId });
    });
}

/* ── Persona/session ownership (BACKLOG.md QS-10) ────────────────────────────
 * localStorage['egeria-persona'] is one shared key read by every Explorer SPA
 * and written by the Portal's persona picker — it has no relationship to
 * which Portal account is actually signed in, and nothing clears it except an
 * explicit Logout. So a persona chosen once on a browser stays cached
 * indefinitely: a *different* Portal account signing in later on the same
 * browser silently inherits it — the Portal header shows the new account, but
 * every Egeria call still executes as whoever's persona was last picked.
 * Tag each stored persona with the portal account id that picked it, and
 * drop it (plus any cached creds/token minted from it) the moment that stops
 * matching the currently-authenticated account, rather than trusting
 * whatever's cached. */
function loadOwnedPersona(portalUserId) {
  try {
    var raw = localStorage.getItem('egeria-persona');
    if (!raw) return null;
    var stored = JSON.parse(raw);
    if (stored.ownerId !== (portalUserId || null)) {
      localStorage.removeItem('egeria-persona');
      localStorage.removeItem('egeria-creds');
      return null;
    }
    return stored;
  } catch (e) { return null; }
}
function saveOwnedPersona(info, portalUserId) {
  var tagged = Object.assign({}, info, { ownerId: portalUserId || null });
  try { localStorage.setItem('egeria-persona', JSON.stringify(tagged)); } catch (e) {}
  return tagged;
}

/* ──────────────────────────────────────────────────────────────────────────
 * Type-graph helpers — promoted from type-explorer.html (2026-08-14) so any
 * screen can walk the /api/types supertype/subtype graph without a private
 * copy. Canonical here now; type-explorer.html no longer keeps its own
 * getChain/getAllProps/getSubs — see SHARE-3 in BACKLOG.md for why duplicate
 * copies of the same logic are worth avoiding in this codebase.
 * ────────────────────────────────────────────────────────────────────────── */

function getChain(name, entities) {
  var chain = [];
  var n = name;
  while (n && entities[n]) {
    chain.unshift(n);
    n = entities[n].supertype;
  }
  return chain;
}

function getAllProps(name, entities) {
  var out = [];
  getChain(name, entities).forEach(function(tn) {
    var t = entities[tn];
    ((t && t.props) || []).forEach(function(p) {
      out.push(Object.assign({}, p, { source: tn }));
    });
  });
  return out;
}

// Direct subtypes only (one level). See getAllSubs below for the full
// transitive tree.
function getSubs(name, entities) {
  return Object.keys(entities).filter(function(n) {
    var t = entities[n];
    return t && t.supertype === name;
  });
}

// Transitive subtypes — needed wherever the direct children aren't enough
// (e.g. Collection's subtype tree is multi-level: Agreement, DigitalProduct,
// SubjectArea, … each have their own children too).
function getAllSubs(name, entities) {
  var direct = getSubs(name, entities);
  var all = direct.slice();
  direct.forEach(function(n) {
    all = all.concat(getAllSubs(n, entities));
  });
  return all;
}

// Fetches /api/types once per mount and returns just the `entities` map (what
// getChain/getSubs/getAllSubs operate on) — pass the same `creds` shape
// already threaded through other egeriaFetch call sites. Returns null while
// loading, {} on error (callers treat both as "nothing to show yet" rather
// than needing a separate error state for what's usually a background lookup
// feeding a picker, not the screen's primary content).
function useTypeGraph(creds) {
  var state = React.useState(null);
  var entities = state[0], setEntities = state[1];
  React.useEffect(function() {
    egeriaFetch('/api/types', creds).then(function(r) {
      return r.ok ? r.json() : Promise.reject(new Error('HTTP ' + r.status));
    }).then(function(data) {
      setEntities((data && data.entities) || {});
    }).catch(function() {
      setEntities({});
    });
    // Mount-once by design: consumers so far (a picker inside a short-lived
    // modal) don't need this to react to creds changing mid-lifetime. If a
    // future consumer does, reconsider before just adding [creds] here —
    // `creds` is often a fresh object each render, which would refetch every
    // render unless the caller already memoizes it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  return entities;
}

/* ──────────────────────────────────────────────────────────────────────────
 * Catalog search — shared by tech-catalog.html's SearchView and
 * type-explorer.html's ExplorerSearchView, both of which hit the exact same
 * /api/catalog/search backend (also reused, hand-duplicated per its own
 * header comment, by demo-portal.html's plain-JS omni-search bar — that one
 * can't share this hook, no React runtime there — see BACKLOG.md NEXT-12).
 * Before 2026-08-14 (BACKLOG.md FIX-7) this ~90-line block of state/debounce/
 * fetch logic plus three helper functions (highlight, escape, group-by-type)
 * were duplicated near-verbatim between the two apps. Consolidated here;
 * each app still owns its OWN result-row rendering, which genuinely differs
 * (Catalog: bulk-select checkboxes + SearchResultCard's type-nav-map.json routing;
 * Explorer: a simpler inline card + onNavigateToElement/_elementIsLinkable).
 * ────────────────────────────────────────────────────────────────────────── */

// Canonical icon-per-category map for search result group headers. Union of
// the two apps' previously-separate (90%-identical) maps — 'valid-values'
// only ever appears in Explorer's data (Catalog doesn't own that type, see
// SearchResultCard's fallback below), harmless to carry in both. 'projects'
// picked Catalog's 📁 (Explorer previously used ◉ — purely cosmetic, no
// behavior tied to the choice).
var CATALOG_SEARCH_CATEGORY_ICONS = {
  'glossary':       '📖',
  'tech-types':     '🔧',
  'data-assets':    '🗄️',
  'infrastructure': '🖧',
  'apis':           '🔗',
  'processes':      '⚙️',
  'projects':       '📁',
  'surveys':        '🔍',
  'valid-values':   '✅',
  'other':          '📦',
};

function _catalogSearchHlEscape(s) { return s.replace(/[&<>"]/g, function(c) { return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); }
// Wraps query-term matches in <mark>; safe against regex-special characters
// in the query itself (escaped before building the RegExp) and against HTML
// injection from the source text (escaped before highlighting).
function highlightHtml(text, q) {
  if (!text) return '';
  var safe = _catalogSearchHlEscape(text);
  if (!q || q.length < 2) return safe;
  try {
    var re = new RegExp('(' + q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'gi');
    return safe.replace(re, '<mark style="background:rgba(251,191,36,.35);color:inherit;border-radius:2px;padding:0 1px">$1</mark>');
  } catch (e) { return safe; }
}

// Result-list section headers group by real typeName, not categoryId --
// categoryId/categoryLabel (_TYPE_CATEGORY in catalog_search_handler.py) only
// curates ~40 of several hundred real Egeria types, so grouping the visible
// list by it means most headings read as the generic "Other" bucket even
// when a search was scoped to one exact, known type (e.g. selecting the
// PersonRole facet still headed the list "Other"). Regrouping by typeName
// here matches the same "trust the real result, not the curated bucket"
// principle typeFacets already uses. categoryId is kept per-type only for
// picking a (harmless, decorative) icon.
function groupCatalogSearchItemsByType(groups) {
  var byType = {};
  (groups || []).forEach(function(g) {
    g.items.forEach(function(it) {
      var key = it.typeName || '(unknown)';
      if (!byType[key]) byType[key] = { typeName: key, categoryId: it.categoryId, items: [] };
      byType[key].items.push(it);
    });
  });
  return Object.values(byType).sort(function(a, b) {
    return b.items.length - a.items.length || a.typeName.localeCompare(b.typeName);
  });
}

// The search state machine itself: debounced free-text query, server-side
// type-facet scoping (re-searches rather than filtering client-side — see
// the comment this carried at each original call site, kept below), loading/
// error/result state. `onReset`, if given, fires at the start of every fresh
// query (not on a facet-toggle re-search) — Catalog uses it to clear a stale
// bulk-selection from a previous, now-invisible result set; Explorer has no
// selection concept and omits it.
function useCatalogSearch(creds, initialQuery, onReset) {
  var _q = React.useState(initialQuery || ''), q = _q[0], setQ = _q[1];
  var _data = React.useState(null), data = _data[0], setData = _data[1];
  var _err = React.useState(null), err = _err[0], setErr = _err[1];
  var _loading = React.useState(false), loading = _loading[0], setLoading = _loading[1];
  // Facet chips come from the BASE (unrestricted) search's typeFacets, kept
  // stable across scoped re-searches so the full breadth stays visible for
  // further toggling — a scoped response's own typeFacets would only ever
  // show the type(s) it was scoped to. Toggling a chip re-searches server-side
  // (metadata_element_subtypes) rather than filtering client-side: page_size
  // caps the base search, so a less-common type can be crowded out of that
  // page entirely — scoping the search itself gets a complete count for it.
  // Safe to do here (unlike a pre-search picker) because these typeNames came
  // from a real prior result, not a curated/guessed list.
  var _baseFacets = React.useState(null), baseFacets = _baseFacets[0], setBaseFacets = _baseFacets[1];
  var _selTypes = React.useState([]), selTypes = _selTypes[0], setSelTypes = _selTypes[1];
  var timer = React.useRef(null);

  function doSearch(query, typeList) {
    var trimmed = (query || '').trim();
    if (!trimmed || trimmed === '*') { setData(null); setErr(null); return; }
    setLoading(true); setErr(null);
    var url = '/api/catalog/search?q=' + encodeURIComponent(trimmed) + '&page_size=200';
    (typeList || []).forEach(function(t) { url += '&types=' + encodeURIComponent(t); });
    egeriaFetch(url, creds)
      .then(function(r) { return r.ok ? r.json() : r.json().then(function(e) { throw new Error(e.detail || r.status); }); })
      .then(function(j) {
        setData(j); setLoading(false);
        if (!typeList || !typeList.length) setBaseFacets(j.typeFacets || []);
        if (j.typeFilterDropped) setSelTypes([]); // server couldn't apply it — don't show a filter that isn't real
      })
      .catch(function(e) { setErr(e.message || String(e)); setLoading(false); });
  }

  function handleInput(e) {
    var val = e.target.value;
    setQ(val);
    setSelTypes([]); setBaseFacets(null);
    // A fresh query is a fresh result set — leftover selections from a
    // previous search are no longer visible as checked boxes anywhere on
    // screen, so silently carrying them into a later "Add to Collection"
    // is a trap (live-verified 2026-08-14: reported as "5 added" when only
    // 1 checkbox was visibly checked). Facet-chip toggles (toggleType) don't
    // go through this function and correctly keep the selection — narrowing
    // the same search is a different action from starting a new one.
    if (onReset) onReset();
    clearTimeout(timer.current);
    if (val.trim().length >= 2) timer.current = setTimeout(function() { doSearch(val, []); }, 400);
    else setData(null);
  }

  function toggleType(tn) {
    var next = selTypes.indexOf(tn) === -1 ? selTypes.concat([tn]) : selTypes.filter(function(t) { return t !== tn; });
    setSelTypes(next);
    doSearch(q, next);
  }

  React.useEffect(function() {
    if (initialQuery && initialQuery.trim().length >= 2) doSearch(initialQuery, []);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  var hasResults = data && data.total > 0;
  var facets = baseFacets || [];
  var typeGroups = hasResults ? groupCatalogSearchItemsByType(data.groups) : [];

  return {
    q: q, setQ: setQ, data: data, err: err, loading: loading,
    facets: facets, selTypes: selTypes, hasResults: hasResults, typeGroups: typeGroups,
    handleInput: handleInput, toggleType: toggleType, doSearch: doSearch,
  };
}

/* ──────────────────────────────────────────────────────────────────────────
 * Bulk selection — shared by any screen that renders a list of elements and
 * wants a "select some, then act on them" flow. Pilot: tech-catalog.html's
 * search results + Add-to-Collection (2026-08-14).
 * ────────────────────────────────────────────────────────────────────────── */

// selected is a Map<guid, {guid, displayName, typeName}> — stores enough per
// item to render a confirm step without re-fetching, not just a bare guid Set.
function useSelection() {
  var state = React.useState(function() { return new Map(); });
  var selected = state[0], setSelected = state[1];

  var toggle = React.useCallback(function(item) {
    setSelected(function(prev) {
      var next = new Map(prev);
      if (next.has(item.guid)) next.delete(item.guid);
      else next.set(item.guid, item);
      return next;
    });
  }, []);

  // Merges into the existing selection rather than replacing it — a
  // per-group "select all" shouldn't clear selections made in other groups.
  var selectAll = React.useCallback(function(items) {
    setSelected(function(prev) {
      var next = new Map(prev);
      items.forEach(function(i) { next.set(i.guid, i); });
      return next;
    });
  }, []);

  var deselectAll = React.useCallback(function(items) {
    setSelected(function(prev) {
      var next = new Map(prev);
      items.forEach(function(i) { next.delete(i.guid); });
      return next;
    });
  }, []);

  var clear = React.useCallback(function() { setSelected(new Map()); }, []);
  var isSelected = React.useCallback(function(guid) { return selected.has(guid); }, [selected]);

  return {
    selected: selected, toggle: toggle, selectAll: selectAll, deselectAll: deselectAll,
    clear: clear, isSelected: isSelected, count: selected.size,
  };
}

// Presentational only — renders nothing when count is 0. actions:
// [{id, label, onClick}].
function BulkActionBar({ count, onClear, actions }) {
  if (!count) return null;
  var el = React.createElement;
  return el('div', {
    style: {
      display: 'flex', alignItems: 'center', gap: 10, padding: '6px 12px',
      background: 'var(--panel)', border: '1px solid var(--border)', borderRadius: 6,
      marginBottom: 8, fontSize: 12,
    },
  },
    el('span', { style: { fontWeight: 600, color: 'var(--text)' } }, count + ' selected'),
    (actions || []).map(function(a) {
      return el('button', {
        key: a.id, onClick: a.onClick,
        style: {
          fontSize: 11, padding: '3px 10px', borderRadius: 4, border: '1px solid var(--accent)',
          background: 'var(--accent)', color: 'var(--bg)', cursor: 'pointer',
        },
      }, a.label);
    }),
    el('button', {
      onClick: onClear,
      style: {
        fontSize: 11, padding: '3px 10px', borderRadius: 4, border: '1px solid var(--border)',
        background: 'transparent', color: 'var(--dim)', cursor: 'pointer', marginLeft: 'auto',
      },
    }, 'Clear')
  );
}

// Two-step "add these to a collection" flow: pick a Collection subtype (from
// the /api/types graph, via useTypeGraph/getAllSubs above), then pick an
// existing collection of that subtype (GET /api/collections/by-type), then
// confirm (POST /api/collections/{guid}/members). v1 scope: existing
// collections only — no inline "create new collection" yet (BACKLOG.md
// Bulk Actions Phase 2). Modal chrome mirrors EgeriaFeedbackWidget's dialog
// below for visual consistency (same overlay/panel/input styling).
// action: 'add' (default) or 'remove' — remove mode always targets an
// existing collection (no "create new", nothing to remove from a collection
// that doesn't exist yet) and calls DELETE .../members instead of POST
// (BACKLOG.md Bulk Actions, task #19, 2026-08-14).
function AddToCollectionModal({ items, creds, action, onClose, onDone }) {
  // Verb picked inside the modal now, not baked into which BulkActionBar
  // button was clicked (Dan's call, 2026-08-18 -- collapses the bar from a
  // button per verb×kind down to one per kind). `action` still seeds the
  // initial tab so any caller not yet updated to the 1-button pattern keeps
  // working unchanged (e.g. "Remove from Collection…" opens straight to the
  // Remove tab instead of defaulting to Add).
  var verbState = React.useState(action === 'remove' ? 'remove' : 'add');
  var verb = verbState[0], setVerb = verbState[1];
  var isRemove = verb === 'remove';
  var entities = useTypeGraph(creds);
  var subtypeState = React.useState('Collection');
  var subtype = subtypeState[0], setSubtype = subtypeState[1];
  // 'existing' picks a collection via GET /api/collections/by-type; 'new'
  // creates one via POST /api/collections first, then adds to it (BACKLOG.md
  // Bulk Actions Phase 2, 2026-08-14). Remove mode never leaves 'existing'.
  var modeState = React.useState('existing');
  var mode = isRemove ? 'existing' : modeState[0], setMode = modeState[1];
  var colsState = React.useState(null); // null = not yet loaded; [] = loaded, empty
  var collections = colsState[0], setCollections = colsState[1];
  var colsLoadingState = React.useState(false);
  var collectionsLoading = colsLoadingState[0], setCollectionsLoading = colsLoadingState[1];
  var colsErrState = React.useState(null);
  var collectionsError = colsErrState[0], setCollectionsError = colsErrState[1];
  var targetState = React.useState(null);
  var target = targetState[0], setTarget = targetState[1];
  var newNameState = React.useState('');
  var newName = newNameState[0], setNewName = newNameState[1];
  var newDescState = React.useState('');
  var newDescription = newDescState[0], setNewDescription = newDescState[1];
  var submittingState = React.useState(false);
  var submitting = submittingState[0], setSubmitting = submittingState[1];
  var resultState = React.useState(null);
  var result = resultState[0], setResult = resultState[1];
  var resultTargetState = React.useState(null); // the collection actually used, incl. newly-created ones
  var resultTarget = resultTargetState[0], setResultTarget = resultTargetState[1];
  var submitErrState = React.useState(null);
  var submitError = submitErrState[0], setSubmitError = submitErrState[1];

  var subtypeOptions = React.useMemo(function() {
    if (!entities) return ['Collection'];
    return ['Collection'].concat(getAllSubs('Collection', entities).slice().sort());
  }, [entities]);

  React.useEffect(function() {
    if (!subtype || mode !== 'existing') return;
    setCollections(null);
    setCollectionsError(null);
    setTarget(null);
    setCollectionsLoading(true);
    egeriaFetch('/api/collections/by-type?type_name=' + encodeURIComponent(subtype), creds)
      .then(function(r) { return r.ok ? r.json() : Promise.reject(new Error('HTTP ' + r.status)); })
      .then(function(list) { setCollections(list || []); setCollectionsLoading(false); })
      .catch(function(e) { setCollectionsError(e.message || String(e)); setCollectionsLoading(false); });
  }, [subtype, mode]);

  function addMembers(collGuid) {
    return egeriaFetch('/api/collections/' + encodeURIComponent(collGuid) + '/members', creds, {
      method: isRemove ? 'DELETE' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ guids: items.map(function(i) { return i.guid; }) }),
    }).then(function(r) { return r.ok ? r.json() : r.json().then(function(e) { throw new Error(e.detail || ('HTTP ' + r.status)); }); });
  }

  function submit() {
    if (submitting) return;
    if (mode === 'existing') {
      if (!target) return;
      setSubmitting(true);
      setSubmitError(null);
      addMembers(target.guid)
        .then(function(res) { setResultTarget(target); setResult(res); setSubmitting(false); if (onDone) onDone(res); })
        .catch(function(e) { setSubmitError(e.message || String(e)); setSubmitting(false); });
    } else {
      if (!newName.trim()) return;
      setSubmitting(true);
      setSubmitError(null);
      egeriaFetch('/api/collections', creds, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ type_name: subtype, display_name: newName.trim(), description: newDescription.trim() || null }),
      })
        .then(function(r) { return r.ok ? r.json() : r.json().then(function(e) { throw new Error(e.detail || ('HTTP ' + r.status)); }); })
        .then(function(created) {
          setResultTarget(created);
          return addMembers(created.guid).then(function(res) { setResult(res); setSubmitting(false); if (onDone) onDone(res); });
        })
        .catch(function(e) { setSubmitError(e.message || String(e)); setSubmitting(false); });
    }
  }

  var el = React.createElement;
  var inp = { width: '100%', boxSizing: 'border-box', background: 'var(--bg)', border: '1px solid var(--border)',
              borderRadius: 6, padding: '7px 9px', color: 'var(--text)', fontSize: 12, fontFamily: 'inherit', outline: 'none' };
  function tabBtn(id, label) {
    var active = mode === id;
    return el('button', {
      key: id, onClick: function() { setMode(id); },
      style: { fontSize: 11, padding: '4px 10px', borderRadius: 4, cursor: 'pointer',
               border: '1px solid ' + (active ? 'var(--accent)' : 'var(--border)'),
               background: active ? 'var(--accent)' : 'transparent',
               color: active ? 'var(--bg)' : 'var(--dim)', fontWeight: active ? 700 : 400 },
    }, label);
  }
  var canSubmit = mode === 'existing' ? !!target : newName.trim().length > 0;

  return el('div', {
    onClick: function(e) { if (e.target === e.currentTarget && !submitting) onClose(); },
    style: { position: 'fixed', inset: 0, zIndex: 1000, background: 'rgba(0,0,0,0.45)',
             display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 24 },
  },
    el('div', { style: { background: 'var(--surface,var(--card))', border: '1px solid var(--border)',
        borderRadius: 12, padding: '22px 26px', width: 420, boxShadow: '0 8px 32px rgba(0,0,0,0.3)' } },

      el('div', { style: { fontWeight: 700, fontSize: 14, marginBottom: 4 } }, isRemove ? 'Remove from Collection' : 'Add to Collection'),
      el('div', { style: { fontSize: 11, color: 'var(--muted)', marginBottom: 14 } },
        items.length + ' element' + (items.length === 1 ? '' : 's') + ' selected'),

      !result && el(React.Fragment, null,
        el('div', { style: { display: 'flex', gap: 6, marginBottom: 14 } },
          ['add', 'remove'].map(function(id) {
            var active = verb === id;
            return el('button', {
              key: id, disabled: submitting,
              onClick: function() { setVerb(id); },
              style: { flex: 1, fontSize: 12, padding: '6px 10px', borderRadius: 6, cursor: submitting ? 'default' : 'pointer',
                       border: '1px solid ' + (active ? 'var(--accent)' : 'var(--border)'),
                       background: active ? 'var(--accent)' : 'transparent',
                       color: active ? 'var(--bg)' : 'var(--dim)', fontWeight: active ? 700 : 400 },
            }, id === 'add' ? 'Add' : 'Remove');
          })
        ),
        el('label', { style: { fontSize: 11, color: 'var(--dim)', display: 'block', marginBottom: 3 } }, 'Collection type'),
        el('select', {
          value: subtype, onChange: function(e) { setSubtype(e.target.value); },
          style: Object.assign({}, inp, { marginBottom: 10 }),
        }, subtypeOptions.map(function(t) { return el('option', { key: t, value: t }, t); })),

        !isRemove && el('div', { style: { display: 'flex', gap: 6, marginBottom: 10 } },
          tabBtn('existing', 'Use existing'), tabBtn('new', 'Create new')),

        mode === 'existing' && el(React.Fragment, null,
          el('label', { style: { fontSize: 11, color: 'var(--dim)', display: 'block', marginBottom: 3 } }, 'Collection'),
          collectionsLoading && el('div', { style: { fontSize: 12, color: 'var(--dim)', padding: '6px 0' } }, 'Loading…'),
          collectionsError && el('div', { style: { fontSize: 12, color: '#f87171', padding: '6px 0' } }, 'Error: ' + collectionsError),
          !collectionsLoading && !collectionsError && collections && collections.length === 0 &&
            el('div', { style: { fontSize: 12, color: 'var(--dim)', padding: '6px 0' } },
              'No existing ' + subtype + ' collections found' + (isRemove ? '.' : ' — try "Create new".')),
          !collectionsLoading && !collectionsError && collections && collections.length > 0 &&
            el('select', {
              value: (target && target.guid) || '',
              onChange: function(e) {
                var c = collections.find(function(x) { return x.guid === e.target.value; });
                setTarget(c || null);
              },
              style: Object.assign({}, inp, { marginBottom: 10 }),
            },
              el('option', { value: '' }, '— choose —'),
              collections.map(function(c) {
                return el('option', { key: c.guid, value: c.guid }, c.displayName || c.qualifiedName || c.guid);
              })
            )
        ),

        mode === 'new' && el(React.Fragment, null,
          el('label', { style: { fontSize: 11, color: 'var(--dim)', display: 'block', marginBottom: 3 } }, 'New ' + subtype + ' name'),
          el('input', {
            type: 'text', value: newName, onChange: function(e) { setNewName(e.target.value); },
            placeholder: 'Display name', style: Object.assign({}, inp, { marginBottom: 8 }),
          }),
          el('textarea', {
            value: newDescription, onChange: function(e) { setNewDescription(e.target.value); },
            placeholder: 'Description (optional)', rows: 2,
            style: Object.assign({}, inp, { resize: 'vertical', marginBottom: 10 }),
          })
        ),

        submitError && el('div', { style: { fontSize: 12, color: '#f87171', marginBottom: 8 } }, 'Error: ' + submitError),

        el('div', { style: { display: 'flex', gap: 8, justifyContent: 'flex-end', marginTop: 10 } },
          el('button', {
            onClick: onClose, disabled: submitting,
            style: { fontSize: 12, padding: '6px 14px', borderRadius: 6, border: '1px solid var(--border)',
                     background: 'transparent', color: 'var(--dim)', cursor: submitting ? 'default' : 'pointer' },
          }, 'Cancel'),
          el('button', {
            onClick: submit, disabled: !canSubmit || submitting,
            style: { fontSize: 12, padding: '6px 14px', borderRadius: 6, border: '1px solid var(--accent)',
                     background: (!canSubmit || submitting) ? 'var(--panel)' : 'var(--accent)',
                     color: (!canSubmit || submitting) ? 'var(--dim)' : 'var(--bg)',
                     cursor: (!canSubmit || submitting) ? 'default' : 'pointer' },
          }, submitting ? (mode === 'new' ? 'Creating…' : (isRemove ? 'Removing…' : 'Adding…'))
                        : (mode === 'new' ? 'Create & Add' : (isRemove ? 'Remove' : 'Add')))
        )
      ),

      result && el(React.Fragment, null,
        el('div', { style: { fontSize: 13, marginBottom: 6 } },
          '✓ ', isRemove ? result.removed.length : result.added.length,
          isRemove ? ' removed from ' : ' added to ', (resultTarget && resultTarget.displayName) || subtype, '.'),
        result.failed && result.failed.length > 0 && el('div', { style: { fontSize: 12, color: '#f87171', marginBottom: 10 } },
          result.failed.length + ' failed:',
          el('ul', { style: { margin: '4px 0 0 18px', padding: 0 } },
            result.failed.map(function(f) {
              return el('li', { key: f.guid }, f.guid + ' — ' + f.error);
            })
          )
        ),
        el('div', { style: { display: 'flex', justifyContent: 'flex-end', marginTop: 10 } },
          el('button', {
            onClick: onClose,
            style: { fontSize: 12, padding: '6px 14px', borderRadius: 6, border: '1px solid var(--accent)',
                     background: 'var(--accent)', color: 'var(--bg)', cursor: 'pointer' },
          }, 'Done')
        )
      )
    )
  );
}

// Bulk zone-membership add/remove — same overlay/header/submit/result chrome
// as AddToCollectionModal (deliberately not unified into one shared shell:
// AddToCollectionModal has ~20 existing call sites across type-explorer.html/
// tech-catalog.html/egeria-insights.html, and retrofitting it into a
// config-driven shell right now would touch all of them for zero behavior
// change — pure risk. This is the second data point; if a third bulk-action
// type (e.g. classify/declassify, BACKLOG.md task #18) shows up, that's the
// signal to actually extract the shared shell both of these would plug into).
//
// Simpler picker than collections' — no "create new" mode (governance zones
// are predefined policy concepts, not something a user spins up ad hoc from
// a bulk-select flow) and no type/subtype selector (one flat list). Backend:
// governance_zones_handler.py — POST/DELETE /api/zone-membership/{zone}/
// members. Unlike collection membership (a relationship, pure blind write),
// zone membership is a classification whose zoneMembership property is a
// list the backend read-modifies-writes per element — see that handler's
// module docstring for why.
function ZoneMembershipModal({ items, creds, action, onClose, onDone }) {
  // Verb picked inside the modal (Dan's call, 2026-08-18) -- same pattern as
  // AddToCollectionModal's verb tabs. `action` still seeds the initial tab
  // for backward compatibility with callers not yet on the 1-button pattern.
  var verbState = React.useState(action === 'remove' ? 'remove' : 'add');
  var verb = verbState[0], setVerb = verbState[1];
  var isRemove = verb === 'remove';
  var zonesState = React.useState(null); // null = not yet loaded; [] = loaded, empty
  var zones = zonesState[0], setZones = zonesState[1];
  var zonesLoadingState = React.useState(true);
  var zonesLoading = zonesLoadingState[0], setZonesLoading = zonesLoadingState[1];
  var zonesErrState = React.useState(null);
  var zonesError = zonesErrState[0], setZonesError = zonesErrState[1];
  var targetState = React.useState(null);
  var target = targetState[0], setTarget = targetState[1]; // the picked zone object ({name, displayName, ...})
  var submittingState = React.useState(false);
  var submitting = submittingState[0], setSubmitting = submittingState[1];
  var resultState = React.useState(null);
  var result = resultState[0], setResult = resultState[1];
  var submitErrState = React.useState(null);
  var submitError = submitErrState[0], setSubmitError = submitErrState[1];

  React.useEffect(function() {
    setZonesLoading(true);
    setZonesError(null);
    egeriaFetch('/api/insights/zones', creds)
      .then(function(r) { return r.ok ? r.json() : Promise.reject(new Error('HTTP ' + r.status)); })
      .then(function(data) { setZones((data && data.zones) || []); setZonesLoading(false); })
      .catch(function(e) { setZonesError(e.message || String(e)); setZonesLoading(false); });
  }, []);

  function submit() {
    if (submitting || !target) return;
    setSubmitting(true);
    setSubmitError(null);
    var url = '/api/zone-membership/' + encodeURIComponent(target.name) + '/members';
    egeriaFetch(url, creds, {
      method: isRemove ? 'DELETE' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ guids: items.map(function(i) { return i.guid; }) }),
    })
      .then(function(r) { return r.ok ? r.json() : r.json().then(function(e) { throw new Error(e.detail || ('HTTP ' + r.status)); }); })
      .then(function(res) { setResult(res); setSubmitting(false); if (onDone) onDone(res); })
      .catch(function(e) { setSubmitError(e.message || String(e)); setSubmitting(false); });
  }

  var el = React.createElement;
  var inp = { width: '100%', boxSizing: 'border-box', background: 'var(--bg)', border: '1px solid var(--border)',
              borderRadius: 6, padding: '7px 9px', color: 'var(--text)', fontSize: 12, fontFamily: 'inherit', outline: 'none' };

  return el('div', {
    onClick: function(e) { if (e.target === e.currentTarget && !submitting) onClose(); },
    style: { position: 'fixed', inset: 0, zIndex: 1000, background: 'rgba(0,0,0,0.45)',
             display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 24 },
  },
    el('div', { style: { background: 'var(--surface,var(--card))', border: '1px solid var(--border)',
        borderRadius: 12, padding: '22px 26px', width: 420, boxShadow: '0 8px 32px rgba(0,0,0,0.3)' } },

      el('div', { style: { fontWeight: 700, fontSize: 14, marginBottom: 4 } }, isRemove ? 'Remove from Governance Zone' : 'Add to Governance Zone'),
      el('div', { style: { fontSize: 11, color: 'var(--muted)', marginBottom: 14 } },
        items.length + ' element' + (items.length === 1 ? '' : 's') + ' selected'),

      !result && el(React.Fragment, null,
        el('div', { style: { display: 'flex', gap: 6, marginBottom: 14 } },
          ['add', 'remove'].map(function(id) {
            var active = verb === id;
            return el('button', {
              key: id, disabled: submitting,
              onClick: function() { setVerb(id); },
              style: { flex: 1, fontSize: 12, padding: '6px 10px', borderRadius: 6, cursor: submitting ? 'default' : 'pointer',
                       border: '1px solid ' + (active ? 'var(--accent)' : 'var(--border)'),
                       background: active ? 'var(--accent)' : 'transparent',
                       color: active ? 'var(--bg)' : 'var(--dim)', fontWeight: active ? 700 : 400 },
            }, id === 'add' ? 'Add' : 'Remove');
          })
        ),
        el('label', { style: { fontSize: 11, color: 'var(--dim)', display: 'block', marginBottom: 3 } }, 'Governance zone'),
        zonesLoading && el('div', { style: { fontSize: 12, color: 'var(--dim)', padding: '6px 0' } }, 'Loading…'),
        zonesError && el('div', { style: { fontSize: 12, color: '#f87171', padding: '6px 0' } }, 'Error: ' + zonesError),
        !zonesLoading && !zonesError && zones && zones.length === 0 &&
          el('div', { style: { fontSize: 12, color: 'var(--dim)', padding: '6px 0' } }, 'No governance zones defined.'),
        !zonesLoading && !zonesError && zones && zones.length > 0 &&
          el('select', {
            value: (target && target.name) || '',
            onChange: function(e) {
              var z = zones.find(function(x) { return x.name === e.target.value; });
              setTarget(z || null);
            },
            style: Object.assign({}, inp, { marginBottom: 10 }),
          },
            el('option', { value: '' }, '— choose —'),
            zones.map(function(z) {
              return el('option', { key: z.guid || z.name, value: z.name }, (z.displayName || z.name) + ' (' + z.count + ')');
            })
          ),

        submitError && el('div', { style: { fontSize: 12, color: '#f87171', marginBottom: 8 } }, 'Error: ' + submitError),

        el('div', { style: { display: 'flex', gap: 8, justifyContent: 'flex-end', marginTop: 10 } },
          el('button', {
            onClick: onClose, disabled: submitting,
            style: { fontSize: 12, padding: '6px 14px', borderRadius: 6, border: '1px solid var(--border)',
                     background: 'transparent', color: 'var(--dim)', cursor: submitting ? 'default' : 'pointer' },
          }, 'Cancel'),
          el('button', {
            onClick: submit, disabled: !target || submitting,
            style: { fontSize: 12, padding: '6px 14px', borderRadius: 6, border: '1px solid var(--accent)',
                     background: (!target || submitting) ? 'var(--panel)' : 'var(--accent)',
                     color: (!target || submitting) ? 'var(--dim)' : 'var(--bg)',
                     cursor: (!target || submitting) ? 'default' : 'pointer' },
          }, submitting ? (isRemove ? 'Removing…' : 'Adding…') : (isRemove ? 'Remove' : 'Add'))
        )
      ),

      result && el(React.Fragment, null,
        el('div', { style: { fontSize: 13, marginBottom: 6 } },
          '✓ ', isRemove ? result.removed.length : result.added.length,
          isRemove ? ' removed from ' : ' added to ', (target && (target.displayName || target.name)) || 'zone', '.'),
        result.failed && result.failed.length > 0 && el('div', { style: { fontSize: 12, color: '#f87171', marginBottom: 10 } },
          result.failed.length + ' failed:',
          el('ul', { style: { margin: '4px 0 0 18px', padding: 0 } },
            result.failed.map(function(f) {
              return el('li', { key: f.guid }, f.guid + ' — ' + f.error);
            })
          )
        ),
        el('div', { style: { display: 'flex', justifyContent: 'flex-end', marginTop: 10 } },
          el('button', {
            onClick: onClose,
            style: { fontSize: 12, padding: '6px 14px', borderRadius: 6, border: '1px solid var(--accent)',
                     background: 'var(--accent)', color: 'var(--bg)', cursor: 'pointer' },
          }, 'Done')
        )
      )
    )
  );
}

/* ──────────────────────────────────────────────────────────────────────────
 * Governance classifications (Confidentiality / Criticality / Impact) — bulk
 * classify/declassify. v1 scope only these three (Dan's call, 2026-08-16);
 * Retention deliberately excluded (its properties are a different shape —
 * retentionBasis/status strings + archiveAfter/deleteAfter timestamps, not
 * a simple level dropdown). See governance_classifications_handler.py's
 * module docstring for the full design rationale, live authorization test
 * (garygeeke and other lower-privilege personas succeed — no permission gate
 * needed), and confirmation that level values come from Egeria's own
 * valid-metadata-values registry (never hardcoded — see the level-property
 * + valid-values-lookup calls in ClassificationModal below).
 * ────────────────────────────────────────────────────────────────────────── */

var CLASSIFICATION_LABELS = {
  confidentiality: 'Confidentiality', criticality: 'Criticality', impact: 'Impact', confidence: 'Confidence',
  prime_word: 'PrimeWord', class_word: 'ClassWord', modifier: 'Modifier',
};

// Egeria's own type definition says these classifications are validFor
// "Referenceable" -- i.e. technically attachable to almost anything,
// including a Notification or ToDo, which doesn't make sense in practice.
// Since Egeria's type model doesn't enforce a narrower rule, the guard is
// curated here per the classifications' own doc guidance ("typically a data
// field, schema attribute or glossary term" -- see
// https://egeria-project.org/types/4/0422-Governed-Data-Classifications/).
// This is a UI-only guard (BulkActionBar hides Classify/Declassify unless
// every selected item passes) -- governance_classifications_handler.py does
// not re-check it server-side.
var CLASSIFICATION_APPLICABLE_SUPERTYPES = ['Asset', 'SchemaAttribute', 'SchemaElement', 'GlossaryTerm'];
function classificationApplicable(item) {
  if (!item) return false;
  var types = [item.typeName].concat(item.superTypeNames || []);
  return types.some(function(t) { return CLASSIFICATION_APPLICABLE_SUPERTYPES.indexOf(t) !== -1; });
}

// Pulls the numeric level out of one of an item's classifications (as
// returned by _extract_classifications in the *_handler.py files: {typeName,
// properties: {...stringified...}}). The three v1 classifications each store
// their level under a differently-named property (confidentialityLevel /
// criticalityLevel / severityLevel -- see governance_classifications_handler.
// py's CLASSIFICATIONS map) but all three end in "Level", so matching that
// suffix avoids hardcoding all three names a second time here. Returns
// undefined if the classification isn't present or has no such property.
// The status of a valid value, for menus. Egeria accepts a deprecated value like any other, so the menus make the difference:
// a menu for searching keeps every value and marks it; a menu for setting one leaves out what isn't in use yet or any more.
var VALID_VALUE_OFFERED = ['', 'ACTIVE', 'APPROVED'];

function validValueMark(v) {
  var status = (v && v.contentStatus) || '';
  return VALID_VALUE_OFFERED.indexOf(status) !== -1 ? '' : ', ' + status.toLowerCase().replace(/_/g, ' ');
}

// `inUse`: the values the elements have now; they stay in the menu whatever their status.
function validValuesToSet(values, inUse) {
  var used = (inUse || []).map(String);
  return values.filter(function(v) { return !validValueMark(v) || used.indexOf(String(v.preferredValue)) !== -1; });
}

function classificationLevelValue(cls) {
  if (!cls || !cls.properties) return undefined;
  var keys = Object.keys(cls.properties);
  for (var i = 0; i < keys.length; i++) {
    if (/Level$/i.test(keys[i])) return cls.properties[keys[i]];
  }
  return undefined;
}


// Module-level cache: sorted-and-joined typeNames -> resolved classification
// keys array. Entity/classification type defs don't change at runtime (same
// assumption governance_classifications_handler.py's own
// _VALID_CLASSIFICATIONS_CACHE makes server-side), so once a given
// type-name combination has been resolved there's no reason to refetch it
// for the life of the page.
var _applicableClassificationsCache = {};

// Replaces the old hardcoded-supertype classificationApplicable() guess with
// a live, per-type-combination lookup against GET /api/classification/
// applicable (Dan's call, 2026-08-17) -- which itself intersects Egeria's
// authoritative ValidMetadataManager.get_valid_classification_types() across
// every distinct type in typeNames, filtered to classifications this app
// actually knows how to bulk set/clear (governance_classifications_handler.
// py's CLASSIFICATIONS registry). typeNames: array of distinct typeName
// strings from the current selection (order-independent, dedup'd by the
// cache key). Returns { names: string[]|null, loading }; names is null only
// while the very first lookup for a given key is in flight.
function useApplicableClassifications(creds, typeNames) {
  var key = (typeNames || []).filter(Boolean).slice().sort().join(',');
  var state = React.useState(function() { return { key: key, names: _applicableClassificationsCache[key] || null }; });
  var st = state[0], setSt = state[1];

  React.useEffect(function() {
    if (!key) { setSt({ key: key, names: [] }); return; }
    if (_applicableClassificationsCache[key]) {
      setSt({ key: key, names: _applicableClassificationsCache[key] });
      return;
    }
    setSt({ key: key, names: null });
    egeriaFetch('/api/classification/applicable?entity_types=' + encodeURIComponent(key), creds)
      .then(function(r) { return r.ok ? r.json() : { classifications: [] }; })
      .then(function(d) {
        var names = d.classifications || [];
        _applicableClassificationsCache[key] = names;
        setSt({ key: key, names: names });
      })
      .catch(function() { setSt({ key: key, names: [] }); });
  }, [key, creds]);

  // Guard against a stale response landing after `key` has already moved on
  // (selection changed types mid-flight) -- only trust st when its key matches.
  return (st.key === key) ? { names: st.names, loading: st.names === null } : { names: null, loading: true };
}

// The verb (Classify/Reclassify/Declassify) is picked inside the modal via
// tabs, not baked into which BulkActionBar button was clicked (Dan's call,
// 2026-08-18 -- same move as AddToCollectionModal/ZoneMembershipModal's
// verb tabs, and it simplifies Reclassify: instead of the caller scanning
// every classification up front to guess which one you meant
// (findCommonClassification, 2026-08-17), you pick the classification name
// first (the searchable dropdown, unchanged) and Reclassify just prefills
// the Level from whatever that specific classification's current value is
// across the selection -- recomputed live below, not resolved by the caller.
// `action`/`initialClassificationName` still seed the initial tab/dropdown
// value so any caller not yet updated to the 1-button pattern keeps working.
function ClassificationModal({ items, creds, action, initialClassificationName, title, applicableClassifications, onClose, onDone }) {
  var verbState = React.useState(action === 'clear' ? 'declassify' : (initialClassificationName ? 'reclassify' : 'classify'));
  var verb = verbState[0], setVerb = verbState[1];
  var isClear = verb === 'declassify';
  // Which classifications the dropdown offers -- callers that have already
  // resolved this via useApplicableClassifications pass it in; falls back to
  // every classification this app knows about for callers that haven't
  // adopted that yet (behavior-identical to before 2026-08-17).
  var offeredKeys = (applicableClassifications && applicableClassifications.length > 0)
    ? applicableClassifications : Object.keys(CLASSIFICATION_LABELS);
  var classNameState = React.useState(initialClassificationName || offeredKeys[0] || 'confidentiality');
  var classificationName = classNameState[0], setClassificationName = classNameState[1];
  var classFilterState = React.useState(''); // free-text filter for the searchable classification dropdown
  var classFilter = classFilterState[0], setClassFilter = classFilterState[1];
  var datalistId = 'classification-modal-options-' + React.useId();
  // "level" (needs a Level dropdown + valid-values lookup) or "marker" (bare
  // apply/clear, e.g. PrimeWord -- no properties at all). Resolved from the
  // level-property endpoint below; defaults to "level" so the UI doesn't
  // flash-hide the Level field before the first fetch resolves.
  var kindState = React.useState('level');
  var kind = kindState[0], setKind = kindState[1];
  var levelsState = React.useState(null); // null = not loaded
  var levels = levelsState[0], setLevels = levelsState[1];
  var statusesReadState = React.useState(true);
  var statusesRead = statusesReadState[0], setStatusesRead = statusesReadState[1];
  var levelsLoadingState = React.useState(true);
  var levelsLoading = levelsLoadingState[0], setLevelsLoading = levelsLoadingState[1];
  var levelsErrState = React.useState(null);
  var levelsError = levelsErrState[0], setLevelsError = levelsErrState[1];
  var levelState = React.useState(''); // selected level value (string of an int)
  var level = levelState[0], setLevel = levelState[1];
  var notesState = React.useState('');
  var notes = notesState[0], setNotes = notesState[1];
  // Extra properties beyond level+notes -- from GET .../schema, which reads
  // Egeria's own ClassificationDef.attributeDefinitions live (Dan's call,
  // 2026-08-17: "present the parameters of the classification and allow a
  // user to optionally fill them out"). All optional; [] for marker
  // classifications and for 'clear' (never fetched then).
  var extraSchemaState = React.useState([]);
  var extraSchema = extraSchemaState[0], setExtraSchema = extraSchemaState[1];
  var extraValuesState = React.useState({}); // { [propName]: string | boolean }
  var extraValues = extraValuesState[0], setExtraValues = extraValuesState[1];
  var showAdvancedState = React.useState(false);
  var showAdvanced = showAdvancedState[0], setShowAdvanced = showAdvancedState[1];
  var submittingState = React.useState(false);
  var submitting = submittingState[0], setSubmitting = submittingState[1];
  var resultState = React.useState(null);
  var result = resultState[0], setResult = resultState[1];
  var submitErrState = React.useState(null);
  var submitError = submitErrState[0], setSubmitError = submitErrState[1];

  // Live Reclassify prefill: whatever level the currently-picked
  // classification already has, IF every selected item shares the same one
  // (each item's .classifications array -- present when the caller passes
  // full term/element objects rather than bare {guid,displayName,typeName}
  // selection entries; falls back to no prefill, same as a blank Classify,
  // if that data isn't there). null = no uniform existing value to prefill.
  var reclassifyPrefill = React.useMemo(function() {
    if (verb !== 'reclassify') return null;
    var label = CLASSIFICATION_LABELS[classificationName];
    if (!label) return null;
    var vals = items.map(function(item) {
      var cls = (item.classifications || []).find(function(c) { return c.typeName === label; });
      return cls ? classificationLevelValue(cls) : undefined;
    });
    var first = vals[0];
    return (first !== undefined && vals.every(function(v) { return v === first; })) ? first : null;
  }, [verb, classificationName, items]);

  // The levels these items have now, whatever their status: a menu never hides what is in use.
  var levelsInUse = items.map(function(item) {
    var cls = (item.classifications || []).find(function(c) { return c.typeName === CLASSIFICATION_LABELS[classificationName]; });
    return cls ? classificationLevelValue(cls) : undefined;
  }).filter(function(v) { return v !== undefined; });

  // Fetch this classification's kind + level-property name, then (for "level"
  // kind only) its valid values -- both come from the live registry
  // (governance_classifications_handler.py's level-property endpoint, then
  // valid_values_handler.py's registry lookup), never hardcoded here. Only
  // needed for classify/reclassify; declassify doesn't need a level either way.
  React.useEffect(function() {
    if (isClear) return;
    setLevelsLoading(true); setLevelsError(null); setLevel(''); setLevels(null);
    egeriaFetch('/api/classification/' + encodeURIComponent(classificationName) + '/level-property', creds)
      .then(function(r) { return r.ok ? r.json() : Promise.reject(new Error('HTTP ' + r.status)); })
      .then(function(d) {
        var k = d.kind || 'level';
        setKind(k);
        if (k !== 'level') { setLevels([]); setLevelsLoading(false); return null; }
        return egeriaFetch('/api/valid-values/lookup?property_name=' + encodeURIComponent(d.level_field), creds);
      })
      .then(function(r) { return (r === null) ? null : (r.ok ? r.json() : Promise.reject(new Error('HTTP ' + r.status))); })
      .then(function(d) {
        if (d === null) return; // marker classification -- nothing more to load
        var vs = (d.values || []).slice().sort(function(a, b) { return Number(a.preferredValue) - Number(b.preferredValue); });
        setLevels(vs);
        setStatusesRead(d.statusesRead !== false);
        setLevelsLoading(false);
        if (reclassifyPrefill !== null && reclassifyPrefill !== undefined) {
          var match = vs.find(function(v) { return String(v.preferredValue) === String(reclassifyPrefill); });
          if (match) setLevel(String(match.preferredValue));
        }
      })
      .catch(function(e) { setLevelsError(e.message || String(e)); setLevelsLoading(false); });
  }, [classificationName, isClear, verb]);

  // Independent of the level-property effect above (different endpoint, and
  // needed regardless of whether the level lookup succeeds) -- fetches this
  // classification's extra editable properties. Backend returns [] for
  // marker-kind classifications and for anything whose schema is exhausted
  // by level+notes, so no local `kind` gating needed here.
  React.useEffect(function() {
    if (isClear) { setExtraSchema([]); return; }
    setExtraValues({});
    setShowAdvanced(false);
    egeriaFetch('/api/classification/' + encodeURIComponent(classificationName) + '/schema', creds)
      .then(function(r) { return r.ok ? r.json() : { properties: [] }; })
      .then(function(d) { setExtraSchema(d.properties || []); })
      .catch(function() { setExtraSchema([]); });
  }, [classificationName, isClear]);

  // Keeps the searchable-dropdown text input in sync with classificationName
  // whenever it changes programmatically (initial mount, or the Reclassify
  // prefill) -- the input's own onChange is what drives it the other way.
  React.useEffect(function() {
    setClassFilter(CLASSIFICATION_LABELS[classificationName] || classificationName);
  }, [classificationName]);

  function submit() {
    if (submitting) return;
    if (!isClear && kind === 'level' && level === '') return;
    setSubmitting(true);
    setSubmitError(null);
    var url = '/api/classification/' + encodeURIComponent(classificationName) + '/members';
    // Only properties the user actually touched are sent -- an empty/untouched
    // field means "let the backend apply its own default" (statusIdentifier=0,
    // confidence=100) rather than overwriting with a blank value.
    var extraProps = {};
    extraSchema.forEach(function(p) {
      var v = extraValues[p.name];
      if (v === undefined || v === null || v === '') return;
      if (p.kind === 'int' || p.kind === 'number') extraProps[p.name] = Number(v);
      else if (p.kind === 'boolean') { if (v) extraProps[p.name] = true; }
      else extraProps[p.name] = v;
    });
    var payload = (isClear || kind !== 'level')
      ? { guids: items.map(function(i) { return i.guid; }) }
      : { guids: items.map(function(i) { return i.guid; }), level: Number(level), notes: notes || undefined,
          extra_properties: Object.keys(extraProps).length ? extraProps : undefined };
    egeriaFetch(url, creds, {
      method: isClear ? 'DELETE' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
      .then(function(r) { return r.ok ? r.json() : r.json().then(function(e) { throw new Error(e.detail || ('HTTP ' + r.status)); }); })
      .then(function(res) { setResult(res); setSubmitting(false); if (onDone) onDone(res); })
      .catch(function(e) { setSubmitError(e.message || String(e)); setSubmitting(false); });
  }

  var el = React.createElement;
  var inp = { width: '100%', boxSizing: 'border-box', background: 'var(--bg)', border: '1px solid var(--border)',
              borderRadius: 6, padding: '7px 9px', color: 'var(--text)', fontSize: 12, fontFamily: 'inherit', outline: 'none' };

  return el('div', {
    onClick: function(e) { if (e.target === e.currentTarget && !submitting) onClose(); },
    style: { position: 'fixed', inset: 0, zIndex: 1000, background: 'rgba(0,0,0,0.45)',
             display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 24 },
  },
    el('div', { style: { background: 'var(--surface,var(--card))', border: '1px solid var(--border)',
        borderRadius: 12, padding: '22px 26px', width: 420, boxShadow: '0 8px 32px rgba(0,0,0,0.3)' } },

      el('div', { style: { fontWeight: 700, fontSize: 14, marginBottom: 4 } },
        title || (verb === 'declassify' ? 'Declassify' : verb === 'reclassify' ? 'Reclassify' : 'Classify')),
      el('div', { style: { fontSize: 11, color: 'var(--muted)', marginBottom: 14 } },
        items.length + ' element' + (items.length === 1 ? '' : 's') + ' selected'),

      !result && el(React.Fragment, null,
        el('div', { style: { display: 'flex', gap: 6, marginBottom: 14 } },
          [['classify', 'Classify'], ['reclassify', 'Reclassify'], ['declassify', 'Declassify']].map(function(pair) {
            var id = pair[0], label = pair[1], active = verb === id;
            return el('button', {
              key: id, disabled: submitting,
              onClick: function() { setVerb(id); },
              style: { flex: 1, fontSize: 12, padding: '6px 8px', borderRadius: 6, cursor: submitting ? 'default' : 'pointer',
                       border: '1px solid ' + (active ? 'var(--accent)' : 'var(--border)'),
                       background: active ? 'var(--accent)' : 'transparent',
                       color: active ? 'var(--bg)' : 'var(--dim)', fontWeight: active ? 700 : 400 },
            }, label);
          })
        ),
        el('label', { style: { fontSize: 11, color: 'var(--dim)', display: 'block', marginBottom: 3 } }, 'Classification'),
        // Searchable dropdown (native <input list> + <datalist>, no extra
        // component needed) -- offeredKeys can run to dozens as more
        // classifications gain set/clear support, so a plain <select>
        // stops being browsable long before then (Dan's call, 2026-08-17).
        el('input', {
          type: 'text', list: datalistId, disabled: submitting,
          value: classFilter,
          placeholder: 'Search classifications…',
          onChange: function(e) {
            var v = e.target.value;
            setClassFilter(v);
            var match = offeredKeys.find(function(k) { return CLASSIFICATION_LABELS[k] === v; });
            if (match) setClassificationName(match);
          },
          style: Object.assign({}, inp, { marginBottom: 10 }),
        }),
        el('datalist', { id: datalistId },
          offeredKeys.map(function(k) {
            return el('option', { key: k, value: CLASSIFICATION_LABELS[k] || k });
          })
        ),

        !isClear && kind === 'level' && el(React.Fragment, null,
          el('label', { style: { fontSize: 11, color: 'var(--dim)', display: 'block', marginBottom: 3 } }, 'Level'),
          levelsLoading && el('div', { style: { fontSize: 12, color: 'var(--dim)', padding: '6px 0' } }, 'Loading…'),
          levelsError && el('div', { style: { fontSize: 12, color: '#f87171', padding: '6px 0' } }, 'Error: ' + levelsError),
          !levelsLoading && !levelsError && levels && el('select', {
            value: level, disabled: submitting,
            onChange: function(e) { setLevel(e.target.value); },
            style: Object.assign({}, inp, { marginBottom: 10 }),
          },
            el('option', { value: '' }, '— choose —'),
            validValuesToSet(levels, levelsInUse).map(function(v) {
              return el('option', { key: v.preferredValue, value: v.preferredValue }, v.displayName + ' (' + v.preferredValue + ')' + validValueMark(v));
            })
          ),
          !levelsLoading && !levelsError && levels && !statusesRead && el('div', { style: { fontSize: 11, color: 'var(--dim)', marginBottom: 10 } },
            levels.length ? 'Couldn\u2019t read which levels are deprecated, so all of them are offered.' : 'Couldn\u2019t read the levels. Close this and try again.'),
          el('label', { style: { fontSize: 11, color: 'var(--dim)', display: 'block', marginBottom: 3 } }, 'Notes (optional)'),
          el('textarea', {
            value: notes, disabled: submitting,
            onChange: function(e) { setNotes(e.target.value); },
            rows: 2,
            style: Object.assign({}, inp, { marginBottom: 10, resize: 'vertical', fontFamily: 'inherit' }),
          }),

          // Everything else this classification's own typedef defines
          // (steward, source, confidence score, ...) -- live from Egeria's
          // ClassificationDef, not hardcoded, so it stays correct as new
          // classifications are added to the registry. Collapsed by default:
          // most bulk-classify actions only need the level.
          extraSchema.length > 0 && el('div', { style: { marginBottom: 10 } },
            el('button', {
              type: 'button', onClick: function() { setShowAdvanced(!showAdvanced); }, disabled: submitting,
              style: { fontSize: 11, color: 'var(--accent)', background: 'transparent', border: 'none',
                       padding: 0, cursor: submitting ? 'default' : 'pointer', textDecoration: 'underline' },
            }, showAdvanced ? '▾ Hide advanced properties' : '▸ Show advanced properties (optional)'),
            showAdvanced && el('div', { style: { marginTop: 8, display: 'flex', flexDirection: 'column', gap: 8 } },
              extraSchema.map(function(p) {
                var val = extraValues[p.name];
                function setVal(v) { setExtraValues(function(prev) { var next = Object.assign({}, prev); next[p.name] = v; return next; }); }
                return el('div', { key: p.name },
                  el('label', {
                    style: { fontSize: 11, color: 'var(--dim)', display: 'flex', alignItems: 'center', gap: 6, marginBottom: 3 },
                    title: p.description || undefined,
                  },
                    p.kind === 'boolean' && el('input', {
                      type: 'checkbox', checked: !!val, disabled: submitting,
                      onChange: function(e) { setVal(e.target.checked); },
                    }),
                    p.name
                  ),
                  p.kind !== 'boolean' && el('input', {
                    type: (p.kind === 'int' || p.kind === 'number') ? 'number' : (p.kind === 'date' ? 'date' : 'text'),
                    value: val || '', disabled: submitting,
                    onChange: function(e) { setVal(e.target.value); },
                    style: inp,
                  })
                );
              })
            )
          )
        ),

        !isClear && kind === 'marker' && !levelsLoading && el('div', { style: { fontSize: 12, color: 'var(--dim)', margin: '2px 0 10px' } },
          'This classification has no additional properties — just apply it.'),

        submitError && el('div', { style: { fontSize: 12, color: '#f87171', marginBottom: 8 } }, 'Error: ' + submitError),

        el('div', { style: { display: 'flex', gap: 8, justifyContent: 'flex-end', marginTop: 10 } },
          el('button', {
            onClick: onClose, disabled: submitting,
            style: { fontSize: 12, padding: '6px 14px', borderRadius: 6, border: '1px solid var(--border)',
                     background: 'transparent', color: 'var(--dim)', cursor: submitting ? 'default' : 'pointer' },
          }, 'Cancel'),
          el('button', {
            onClick: submit, disabled: (!isClear && kind === 'level' && level === '') || submitting,
            style: { fontSize: 12, padding: '6px 14px', borderRadius: 6, border: '1px solid var(--accent)',
                     background: ((!isClear && kind === 'level' && level === '') || submitting) ? 'var(--panel)' : 'var(--accent)',
                     color: ((!isClear && kind === 'level' && level === '') || submitting) ? 'var(--dim)' : 'var(--bg)',
                     cursor: ((!isClear && kind === 'level' && level === '') || submitting) ? 'default' : 'pointer' },
          }, submitting ? (isClear ? 'Clearing…' : 'Setting…') : (isClear ? 'Clear' : 'Set'))
        )
      ),

      result && el(React.Fragment, null,
        el('div', { style: { fontSize: 13, marginBottom: 6 } },
          '✓ ', isClear ? result.removed.length : result.added.length,
          isClear ? ' cleared.' : ' classified.'),
        result.failed && result.failed.length > 0 && el('div', { style: { fontSize: 12, color: '#f87171', marginBottom: 10 } },
          result.failed.length + ' failed:',
          el('ul', { style: { margin: '4px 0 0 18px', padding: 0 } },
            result.failed.map(function(f) {
              return el('li', { key: f.guid }, f.guid + ' — ' + f.error);
            })
          )
        ),
        el('div', { style: { display: 'flex', justifyContent: 'flex-end', marginTop: 10 } },
          el('button', {
            onClick: onClose,
            style: { fontSize: 12, padding: '6px 14px', borderRadius: 6, border: '1px solid var(--accent)',
                     background: 'var(--accent)', color: 'var(--bg)', cursor: 'pointer' },
          }, 'Done')
        )
      )
    )
  );
}

/* ──────────────────────────────────────────────────────────────────────────
 * Egeria Feedback widgets (likes / ratings / comments) — shared by both SPAs.
 * Behaviour-identical extraction from type-explorer.html (canonical). They use
 * /api/egeria-feedback/*, which decides from the sign-in what this person may do and says so in its answer.
 * ────────────────────────────────────────────────────────────────────────── */

// Likes, ratings and comments are written as the person signed in. Both widgets take the page's sign-in from
// CredContext, so a screen that shows one passes nothing; `creds` overrides it. A page that shows either must provide
// CredContext. Without a sign-in, or with `readOnly`, the feedback is shown without the controls that change it.
function _feedbackFetch(url, creds, opts) {
  // Reading with no token yet is a plain request: the server reads the Portal's own sign-in cookie, or answers as for nobody.
  // X-Portal-Page says that a change comes from this page; the server needs it when it uses the cookie.
  if (opts && opts.method) opts = Object.assign({}, opts, { headers: Object.assign({ 'X-Portal-Page': '1' }, opts.headers) });
  return (creds && creds.token) || _changesEgeria(url, opts) ? egeriaFetch(url, creds, opts) : fetch(url, opts);
}
function _useFeedbackCreds(creds) {
  var provided = React.useContext(CredContext);
  return creds === undefined ? provided : creds;
}
// The answer as JSON, or an Error with the server's reason. `fallback` is for an answer that gives none.
function _feedbackJson(url, creds, opts, fallback) {
  return _feedbackFetch(url, creds, opts).then(function(r) {
    if (r.ok) return r.json();
    return r.json().catch(function() { return {}; }).then(function(d) {
      throw new Error(typeof d.detail === 'string' && d.detail ? d.detail : fallback + ' (HTTP ' + r.status + ')');
    });
  }, function() { throw new Error(fallback + ': the Portal didn\u2019t answer.'); });
}
function _feedbackProblem(text) {
  return text ? React.createElement('div', { role: 'alert', style: { color: '#f87171', fontSize: 11, marginTop: 4 } }, text) : null;
}

// ── EgeriaFeedbackWidget ──────────────────────────────────────────────────────

function EgeriaFeedbackWidget({ guid, creds: ownCreds, readOnly: askedReadOnly }) {
  var creds = _useFeedbackCreds(ownCreds);
  var _dataState       = React.useState(null),  feedbackData = _dataState[0],       setFeedbackData = _dataState[1];
  var _loadState       = React.useState(true),  loading      = _loadState[0],       setLoading      = _loadState[1];
  var _showRateState   = React.useState(false), showRate     = _showRateState[0],   setShowRate     = _showRateState[1];
  var _hoverState      = React.useState(0),     hoverStar    = _hoverState[0],      setHoverStar    = _hoverState[1];
  var _likeLoadState   = React.useState(false), likeLoading  = _likeLoadState[0],   setLikeLoading  = _likeLoadState[1];
  var _rateLoadState   = React.useState(false), rateLoading  = _rateLoadState[0],   setRateLoading  = _rateLoadState[1];
  var _readErrState    = React.useState(''),    readErr      = _readErrState[0],    setReadErr      = _readErrState[1];
  var _writeErrState   = React.useState(''),    writeErr     = _writeErrState[0],   setWriteErr     = _writeErrState[1];

  React.useEffect(function() {
    if (!guid) return;
    var cancelled = false;                               // an answer for an element that is no longer shown
    setLoading(true); setFeedbackData(null); setReadErr(''); setWriteErr('');
    _feedbackJson('/api/egeria-feedback/' + encodeURIComponent(guid), creds, undefined, 'Couldn\u2019t read the likes and ratings')
      .then(function(d) { if (!cancelled) { setFeedbackData(d); setLoading(false); } })
      .catch(function(e) { if (!cancelled) { setReadErr(e.message); setLoading(false); } });
    return function() { cancelled = true; };
  }, [guid, creds && creds.token]);

  function handleLike() {
    if (askedReadOnly || likeLoading || !feedbackData || !feedbackData.canWrite || feedbackData.likes_error) return;
    setLikeLoading(true); setWriteErr('');
    _feedbackJson('/api/egeria-feedback/' + encodeURIComponent(guid) + '/like', creds, { method: 'POST' }, 'Couldn\u2019t change your like')
      .then(function(d) { setFeedbackData(function(p) { return Object.assign({}, p, d); }); })
      .catch(function(e) { setWriteErr(e.message); })
      .finally(function() { setLikeLoading(false); });
  }

  function handleStar(n) {
    if (askedReadOnly || rateLoading || !feedbackData || !feedbackData.canWrite) return;
    setRateLoading(true); setWriteErr('');
    var sameRating = n === feedbackData.my_rating;
    var url = '/api/egeria-feedback/' + encodeURIComponent(guid) + '/rating';
    var opts = sameRating
      ? { method: 'DELETE' }
      : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ star_rating: n }) };
    _feedbackJson(url, creds, opts, 'Couldn\u2019t save your rating')
      .then(function(d) {
        setFeedbackData(function(p) { return Object.assign({}, p, d); });
        setShowRate(false); setHoverStar(0);
      })
      .catch(function(e) { setWriteErr(e.message); })
      .finally(function() { setRateLoading(false); });
  }

  if (readErr) return _feedbackProblem(readErr);
  if (loading || !feedbackData) return null;

  var liked = feedbackData.my_like;
  var readOnly = askedReadOnly || !feedbackData.canWrite;
  var likeStyle = {
    cursor: (likeLoading || readOnly) ? 'default' : 'pointer',
    color:  liked ? '#f87171' : 'var(--muted)',
    opacity: likeLoading ? 0.5 : 1,
    fontWeight: 600, fontSize: 13, letterSpacing: '0.02em',
  };

  var avgRating = feedbackData.avg_rating;
  var avgStars = avgRating !== null
    ? '★'.repeat(Math.round(avgRating)) + '☆'.repeat(5 - Math.round(avgRating))
    : null;
  // A rating of "not recommended" has no stars, so it is said in words.
  var notRecommended = feedbackData.not_recommended || 0;
  var starred = (feedbackData.ratings_count || 0) - notRecommended;

  var starPicker = showRate
    ? React.createElement('span', { style: { display: 'inline-flex', alignItems: 'center', gap: 1, marginLeft: 4 } },
        [1,2,3,4,5].map(function(n) {
          var active = (hoverStar || feedbackData.my_rating || 0) >= n;
          return React.createElement('span', {
            key: n,
            onClick: function(e) { e.stopPropagation(); handleStar(n); },
            onMouseEnter: function() { setHoverStar(n); },
            onMouseLeave: function() { setHoverStar(0); },
            title: feedbackData.my_rating === n ? 'Remove your rating' : n + ' star' + (n > 1 ? 's' : ''),
            style: {
              fontSize: 16, cursor: rateLoading ? 'default' : 'pointer',
              color: active ? '#f59e0b' : 'var(--dim)',
              opacity: rateLoading ? 0.5 : 1,
            }
          }, active ? '★' : '☆');
        }),
        React.createElement('span', {
          onClick: function(e) { e.stopPropagation(); setShowRate(false); setHoverStar(0); },
          style: { fontSize: 10, color: 'var(--muted)', cursor: 'pointer', marginLeft: 4 }
        }, '✕')
      )
    : null;

  var ratingDisplay = !showRate
    ? React.createElement('span', {
        onClick: function() { if (!readOnly) setShowRate(true); },
        title: readOnly ? 'Sign in to rate' : (feedbackData.my_rating != null ? 'Change your rating' : 'Rate this'),
        style: { cursor: readOnly ? 'default' : 'pointer' }
      },
        avgStars || notRecommended
        ? React.createElement(React.Fragment, null,
            avgStars && React.createElement('span', { style: { color: '#f59e0b', letterSpacing: '0.05em' } }, avgStars),
            avgStars && starred > 1 && React.createElement('span', { style: { color: 'var(--dim)', fontSize: 10, marginLeft: 3 } }, '(' + starred + ')'),
            notRecommended > 0 && React.createElement('span', { style: { color: 'var(--muted)', fontSize: 11, marginLeft: avgStars ? 6 : 0 } },
              'Not recommended' + (avgStars || notRecommended > 1 ? ' (' + notRecommended + ')' : ''))
          )
        : React.createElement('span', { style: { color: 'var(--muted)', fontSize: 11 } }, readOnly ? 'No ratings' : 'Rate ★')
      )
    : null;

  return React.createElement('div', {
    style: { display: 'flex', alignItems: 'center', gap: 8, marginTop: 6, marginBottom: 2, fontSize: 12, userSelect: 'none' }
  },
    React.createElement(CurrentNotAsOfNote, null),
    React.createElement('span', { onClick: handleLike, title: readOnly ? 'Sign in to like' : (liked ? 'Unlike' : 'Like'), style: likeStyle },
      '♥ ' + (feedbackData.likes_error ? '?' : feedbackData.likes_count)),
    React.createElement('span', { style: { color: 'var(--border)' } }, '|'),
    feedbackData.ratings_error ? null : ratingDisplay,
    feedbackData.ratings_error ? null : starPicker,
    _feedbackProblem([feedbackData.likes_error, feedbackData.ratings_error, writeErr].filter(Boolean).join(' '))
  );
}

// ── EgeriaCommentsSection ─────────────────────────────────────────────────────

function EgeriaCommentsSection({ guid, creds: ownCreds, readOnly: askedReadOnly }) {
  var creds = _useFeedbackCreds(ownCreds);
  var TYPES = ['STANDARD_COMMENT','QUESTION','ANSWER','SUGGESTION','USAGE_EXPERIENCE','REQUIREMENT','OTHER'];
  var TYPE_COLOR = {
    STANDARD_COMMENT: 'var(--muted)', QUESTION: '#60a5fa', ANSWER: '#34d399',
    SUGGESTION: '#a78bfa', USAGE_EXPERIENCE: '#fbbf24', REQUIREMENT: '#f87171', OTHER: 'var(--dim)'
  };
  var TYPE_LABEL = {
    STANDARD_COMMENT: 'Comment', QUESTION: 'Question', ANSWER: 'Answer',
    SUGGESTION: 'Suggestion', USAGE_EXPERIENCE: 'Usage', REQUIREMENT: 'Requirement', OTHER: 'Other'
  };

  var _cState  = React.useState([]),                 comments    = _cState[0],    setComments    = _cState[1];
  var _lState  = React.useState(true),               loading     = _lState[0],    setLoading     = _lState[1];
  var _tState  = React.useState(''),                 text        = _tState[0],    setText        = _tState[1];
  var _ctState = React.useState('STANDARD_COMMENT'), commentType = _ctState[0],   setCommentType = _ctState[1];
  var _sState  = React.useState(false),              submitting  = _sState[0],    setSubmitting  = _sState[1];
  var _eState  = React.useState(''),                 errMsg      = _eState[0],    setErrMsg      = _eState[1];
  // editing: null | { guid, text, commentType }
  var _edState = React.useState(null),               editing     = _edState[0],   setEditing     = _edState[1];
  var _esState = React.useState(false),              editSaving  = _esState[0],   setEditSaving  = _esState[1];
  var _eeState = React.useState(''),                 editErr     = _eeState[0],   setEditErr     = _eeState[1];
  // replying: null | { guid, text }, the comment being answered. A reply that fails keeps what was typed.
  var _rpState = React.useState(null),               replying    = _rpState[0],   setReplying    = _rpState[1];
  var _rsState = React.useState(false),              replySaving = _rsState[0],   setReplySaving = _rsState[1];
  var _rrState = React.useState(''),                 replyErr    = _rrState[0],   setReplyErr    = _rrState[1];
  // readErr: why the comments aren't shown. delErr: null | { guid, text }, a delete that was refused.
  var _reState = React.useState(''),                 readErr     = _reState[0],   setReadErr     = _reState[1];
  var _deState = React.useState(null),               delErr      = _deState[0],   setDelErr      = _deState[1];

  // canWrite: null until an answer has said whether this person may comment. A failed read leaves it as it was, so what
  // is typed stays on the page.
  var _cwState = React.useState(null),               canWrite    = _cwState[0],   setCanWrite    = _cwState[1];
  var readOnly = askedReadOnly || !canWrite;

  // The comments an answer carries, or why there are none to show.
  function show(d) {
    if (d && typeof d.canWrite === 'boolean') setCanWrite(d.canWrite);
    var got = d && Array.isArray(d.comments);
    setComments(got ? d.comments : []);
    setReadErr(got ? '' : (d && d.error) || 'Couldn\u2019t read the comments: the answer wasn\u2019t understood.');
    setDelErr(null);
  }

  React.useEffect(function() {
    if (!guid) return;
    var cancelled = false;                               // an answer for an element that is no longer shown
    setLoading(true); setReadErr(''); setDelErr(null);
    _feedbackJson('/api/egeria-feedback/' + encodeURIComponent(guid) + '/comments', creds, undefined, 'Couldn\u2019t read the comments')
      .then(function(d) { if (!cancelled) { show(d); setLoading(false); } })
      .catch(function(e) { if (!cancelled) { show({ error: e.message }); setLoading(false); } });
    return function() { cancelled = true; };
  }, [guid, creds && creds.token]);

  function handleSubmit() {
    if (!text.trim() || submitting) return;
    setSubmitting(true); setErrMsg('');
    _feedbackJson('/api/egeria-feedback/' + encodeURIComponent(guid) + '/comments', creds, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ comment_type: commentType, text: text.trim() })
    }, 'Couldn\u2019t add the comment')
      .then(function(d) { show(d); setText(''); })
      .catch(function(e) { setErrMsg(e.message || 'Failed to post comment'); })
      .finally(function() { setSubmitting(false); });
  }

  function countAll(list) { return (list || []).reduce(function(n, c) { return n + 1 + countAll(c.replies); }, 0); }

  function handleReply() {
    if (!replying || !replying.text.trim() || replySaving) return;
    setReplySaving(true); setReplyErr('');
    _feedbackJson('/api/egeria-feedback/' + encodeURIComponent(guid) + '/comments', creds, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: replying.text.trim(), reply_to: replying.guid })
    }, 'Couldn\u2019t add the reply')
      .then(function(d) { show(d); setReplying(null); })
      .catch(function(e) { setReplyErr(e.message); })
      .finally(function() { setReplySaving(false); });
  }

  function handleDelete(cguid) {
    setDelErr(null);
    _feedbackJson('/api/egeria-feedback/' + encodeURIComponent(guid) + '/comments/' + encodeURIComponent(cguid), creds, { method: 'DELETE' },
                  'Couldn\u2019t delete the comment')
      .then(function(d) { show(d); if (editing && editing.guid === cguid) setEditing(null); })
      .catch(function(e) { setDelErr({ guid: cguid, text: e.message }); });   // the list stays as it is
  }

  function startEdit(c) {
    setEditing({ guid: c.guid, text: c.text, commentType: c.commentType || 'STANDARD_COMMENT' });
    setEditErr('');
  }

  function handleEditSave() {
    if (!editing || !editing.text.trim() || editSaving) return;
    setEditSaving(true); setEditErr('');
    _feedbackJson('/api/egeria-feedback/' + encodeURIComponent(guid) + '/comments/' + encodeURIComponent(editing.guid), creds, {
      method: 'PUT', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ comment_type: editing.commentType, text: editing.text.trim() })
    }, 'Couldn\u2019t save the comment')
      .then(function(d) { show(d); setEditing(null); })
      .catch(function(e) { setEditErr(e.message || 'Save failed'); })
      .finally(function() { setEditSaving(false); });
  }

  var btnBase = { border: 'none', borderRadius: 4, fontSize: 11, fontWeight: 600, cursor: 'pointer', padding: '3px 10px' };

  // `under`: this comment is a reply. Reply is offered on the comment itself, so a conversation stays under it.
  function renderComment(c, under) {
    var replies = c.replies || [], answers = c.commentType === 'QUESTION';
    var col = TYPE_COLOR[c.commentType] || 'var(--muted)';
    var isEditing = editing && editing.guid === c.guid;

    return React.createElement('div', { key: c.guid, style: { borderLeft: '3px solid ' + col, paddingLeft: 10, marginBottom: 12, fontSize: 12 } },
      React.createElement('div', { style: { display: 'flex', alignItems: 'center', gap: 6, marginBottom: 4, flexWrap: 'wrap' } },
        React.createElement('span', { style: { fontSize: 10, fontWeight: 700, color: col, textTransform: 'uppercase' } }, TYPE_LABEL[c.commentType] || c.commentType),
        React.createElement('span', { style: { color: 'var(--dim)', fontSize: 10 } }, c.createdBy || 'unknown'),
        c.createTime && React.createElement('span', { style: { color: 'var(--dim)', fontSize: 10 } }, '· ' + new Date(c.createTime).toLocaleDateString()),
        !isEditing && !readOnly && under !== true && React.createElement('button', {
          onClick: function() { setReplying({ guid: c.guid, text: '' }); setReplyErr(''); },
          style: Object.assign({}, btnBase, { marginLeft: 'auto', background: 'var(--hover)', color: 'var(--muted)' })
        }, answers ? 'Answer' : 'Reply'),
        !isEditing && !readOnly && c.canEdit && React.createElement('button', {
          onClick: function() { startEdit(c); },
          title: 'Edit your comment',
          style: Object.assign({}, btnBase, { marginLeft: under === true ? 'auto' : undefined, background: 'var(--hover)', color: 'var(--muted)' })
        }, 'Edit'),
        !isEditing && !readOnly && c.canDelete && React.createElement('button', {
          onClick: function() { handleDelete(c.guid); },
          title: c.canEdit ? 'Delete your comment' : 'Delete this comment (administrator)',
          style: Object.assign({}, btnBase, { marginLeft: c.canEdit || under !== true ? undefined : 'auto', background: 'rgba(248,113,113,.1)', color: '#f87171' })
        }, 'Delete')
      ),
      isEditing
        ? React.createElement('div', null,
            React.createElement('div', { style: { marginBottom: 4 } },
              React.createElement('select', {
                value: editing.commentType,
                onChange: function(e) { setEditing(Object.assign({}, editing, { commentType: e.target.value })); },
                style: { background: 'var(--card)', border: '1px solid var(--border)', borderRadius: 4, color: 'var(--text)', fontSize: 11, padding: '3px 6px' }
              },
                TYPES.map(function(t) { return React.createElement('option', { key: t, value: t }, TYPE_LABEL[t]); })
              )
            ),
            React.createElement('textarea', {
              value: editing.text,
              onChange: function(e) { setEditing(Object.assign({}, editing, { text: e.target.value })); },
              onKeyDown: function(e) { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) handleEditSave(); },
              rows: 3,
              style: { width: '100%', background: 'var(--card)', border: '1px solid var(--accent)', borderRadius: 4, color: 'var(--text)', fontSize: 12, padding: '6px 8px', resize: 'vertical', fontFamily: 'inherit', lineHeight: 1.5, outline: 'none', marginBottom: 4 }
            }),
            React.createElement('div', { style: { display: 'flex', gap: 6 } },
              React.createElement('button', {
                onClick: handleEditSave, disabled: editSaving || !editing.text.trim(),
                style: Object.assign({}, btnBase, { background: 'var(--accent)', color: '#fff', padding: '4px 14px' })
              }, editSaving ? '…' : 'Save'),
              React.createElement('button', {
                onClick: function() { setEditing(null); setEditErr(''); },
                style: Object.assign({}, btnBase, { background: 'var(--hover)', color: 'var(--muted)', padding: '4px 14px' })
              }, 'Cancel')
            ),
            editErr && React.createElement('div', { style: { color: '#f87171', fontSize: 11, marginTop: 4 } }, editErr)
          )
        : React.createElement('div', { style: { color: 'var(--text)', lineHeight: 1.55, whiteSpace: 'pre-wrap', wordBreak: 'break-word' } }, c.text),
      delErr && delErr.guid === c.guid ? _feedbackProblem(delErr.text) : null,
      replies.length > 0 && React.createElement('div', { style: { marginTop: 8, marginLeft: 8 } }, replies.map(function(r) { return renderComment(r, true); })),
      replying && replying.guid === c.guid && !readOnly && React.createElement('div', { style: { marginTop: 8, marginLeft: 8 } },
        React.createElement('textarea', {
          value: replying.text, autoFocus: true, rows: 2,
          onChange: function(e) { setReplying({ guid: c.guid, text: e.target.value }); },
          onKeyDown: function(e) { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) handleReply(); },
          placeholder: answers ? 'Write an answer… (Ctrl/Cmd+Enter to post)' : 'Write a reply… (Ctrl/Cmd+Enter to post)',
          style: { width: '100%', background: 'var(--card)', border: '1px solid var(--accent)', borderRadius: 4, color: 'var(--text)', fontSize: 12, padding: '6px 8px', resize: 'vertical', fontFamily: 'inherit', lineHeight: 1.5, outline: 'none', marginBottom: 4 }
        }),
        React.createElement('div', { style: { display: 'flex', gap: 6 } },
          React.createElement('button', {
            onClick: handleReply, disabled: replySaving || !replying.text.trim(),
            style: Object.assign({}, btnBase, { background: 'var(--accent)', color: '#fff', padding: '4px 14px' })
          }, replySaving ? '…' : (answers ? 'Post answer' : 'Post reply')),
          React.createElement('button', {
            onClick: function() { setReplying(null); setReplyErr(''); },
            style: Object.assign({}, btnBase, { background: 'var(--hover)', color: 'var(--muted)', padding: '4px 14px' })
          }, 'Cancel')
        ),
        _feedbackProblem(replyErr)
      )
    );
  }

  return React.createElement('div', { style: { marginTop: 28, borderTop: '1px solid var(--border)', paddingTop: 16 } },
    React.createElement('div', { style: { fontSize: 11, fontWeight: 700, color: 'var(--dim)', textTransform: 'uppercase', letterSpacing: '0.06em', marginBottom: 10, display: 'flex', alignItems: 'center', gap: 6 } },
      'Comments',
      !loading && !readErr && React.createElement('span', { style: { background: 'rgba(96,165,250,.12)', color: 'var(--accent)', borderRadius: 8, padding: '0 6px', fontSize: 10, fontWeight: 600 } }, countAll(comments)),
      React.createElement(CurrentNotAsOfNote, null)
    ),
    loading
      ? React.createElement('div', { style: { fontSize: 12, color: 'var(--dim)', marginBottom: 12 } }, 'Loading…')
      : readErr ? React.createElement('div', { 'data-comments-unread': '', style: { marginBottom: 12 } }, _feedbackProblem(readErr))
      : comments.length === 0
        ? React.createElement('div', { style: { fontSize: 12, color: 'var(--dim)', marginBottom: 12, fontStyle: 'italic' } }, 'No comments yet.')
        : React.createElement('div', { style: { marginBottom: 12 } }, comments.map(function(c) { return renderComment(c); })),
    (askedReadOnly || canWrite === false) && React.createElement('div', { style: { fontSize: 12, color: 'var(--dim)', fontStyle: 'italic' } }, 'Sign in to comment.'),
    !readOnly && React.createElement('div', { style: { marginBottom: 6 } },
      React.createElement('select', {
        value: commentType,
        onChange: function(e) { setCommentType(e.target.value); },
        style: { background: 'var(--card)', border: '1px solid var(--border)', borderRadius: 4, color: 'var(--text)', fontSize: 11, padding: '3px 6px', cursor: 'pointer' }
      },
        TYPES.map(function(t) { return React.createElement('option', { key: t, value: t }, TYPE_LABEL[t]); })
      )
    ),
    !readOnly && React.createElement('div', { style: { display: 'flex', gap: 6 } },
      React.createElement('textarea', {
        value: text,
        onChange: function(e) { setText(e.target.value); },
        onKeyDown: function(e) { if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) handleSubmit(); },
        placeholder: 'Write a comment… (Ctrl/Cmd+Enter to post)',
        rows: 3,
        style: { flex: 1, background: 'var(--card)', border: '1px solid var(--border)', borderRadius: 4, color: 'var(--text)', fontSize: 12, padding: '6px 8px', resize: 'vertical', fontFamily: 'inherit', lineHeight: 1.5, outline: 'none' }
      }),
      React.createElement('button', {
        onClick: handleSubmit, disabled: submitting || !text.trim(),
        style: { alignSelf: 'flex-end', padding: '6px 14px', borderRadius: 4, border: 'none', background: (text.trim() && !submitting) ? 'var(--accent)' : 'var(--hover)', color: (text.trim() && !submitting) ? '#fff' : 'var(--dim)', cursor: (text.trim() && !submitting) ? 'pointer' : 'not-allowed', fontSize: 12, fontWeight: 600, flexShrink: 0 }
      }, submitting ? '…' : 'Post')
    ),
    errMsg && React.createElement('div', { style: { color: '#f87171', fontSize: 11, marginTop: 4 } }, errMsg)
  );
}

/* ──────────────────────────────────────────────────────────────────────────
 * Demo "Share your feedback" floating button (per-page feedback → /api/demo-feedback).
 * Canonical = the Egeria Explorer version (the richer superset: category +
 * "want a response"/consent). Shared by both SPAs. The Tech Catalog used to
 * carry a stripped-down copy that prefixed the page with "tech-catalog/"; pass
 * pagePrefix="tech-catalog/" to reproduce that. _SESSION_ID is a per-tab id.
 * ────────────────────────────────────────────────────────────────────────── */

var _SESSION_ID = (function() {
  try {
    var id = sessionStorage.getItem('_egeria_session_id');
    if (!id) {
      id = (crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(36) + Math.random().toString(36).substr(2));
      sessionStorage.setItem('_egeria_session_id', id);
    }
    return id;
  } catch(e) { return 'anon-' + Date.now(); }
})();

// Props: section, persona, demoMode, srvManaged, pagePrefix (optional)
// Draggable position, persisted per-browser (shared localStorage key across
// every portal app, since this component is loaded from one static file and
// the button should stay wherever the user last put it regardless of which
// page they're on — moving it once should mean it's out of the way
// everywhere, not just on the page they moved it on).
var _FEEDBACK_POS_KEY = 'egeria-feedback-btn-pos';
function _loadFeedbackPos() {
  try {
    var raw = localStorage.getItem(_FEEDBACK_POS_KEY);
    if (!raw) return null;
    var p = JSON.parse(raw);
    if (typeof p.right === 'number' && typeof p.bottom === 'number') return p;
  } catch (e) {}
  return null;
}

function FeedbackButton({ section, persona, demoMode, srvManaged, pagePrefix }) {
  var _openState      = React.useState(false), open       = _openState[0],      setOpen       = _openState[1];
  var _rateState      = React.useState(0),     rating     = _rateState[0],      setRating     = _rateState[1];
  var _hoverState     = React.useState(0),     hover      = _hoverState[0],     setHover      = _hoverState[1];
  var _commentState   = React.useState(''),    comment    = _commentState[0],   setComment    = _commentState[1];
  var _emailState     = React.useState(''),    email      = _emailState[0],     setEmail      = _emailState[1];
  var _catState       = React.useState(''),    category   = _catState[0],       setCategory   = _catState[1];
  var _wantsState     = React.useState(false), wantsResp  = _wantsState[0],     setWantsResp  = _wantsState[1];
  var _consentState   = React.useState(false), consent    = _consentState[0],   setConsent    = _consentState[1];
  var _subState       = React.useState(false), submitted  = _subState[0],       setSubmitted  = _subState[1];
  var _submitting     = React.useState(false), submitting = _submitting[0],     setSubmitting = _submitting[1];

  // Draggable floating button — see _FEEDBACK_POS_KEY above. `posRef` is the
  // authoritative current position during a drag (updated synchronously on
  // every pointermove); `pos` state exists only to trigger re-renders for
  // the visible position. Reading posRef.current on pointerup (rather than
  // the `pos` closure) avoids persisting a stale position if React hasn't
  // finished re-rendering yet.
  var _posState = React.useState(function() { return _loadFeedbackPos() || { right: 20, bottom: 20 }; }),
      pos = _posState[0], setPos = _posState[1];
  var _draggingState = React.useState(false), dragging = _draggingState[0], setDragging = _draggingState[1];
  var posRef = React.useRef(pos);
  var btnRef = React.useRef(null);
  var dragRef = React.useRef({ active: false, moved: false, startX: 0, startY: 0, startRight: 0, startBottom: 0 });

  // Document-level mousemove/mouseup listeners (attached on mousedown,
  // removed on mouseup) rather than element-scoped pointer events +
  // setPointerCapture — the capture-based approach didn't reliably track
  // drags that move fast enough for the cursor to leave the small button's
  // own bounds between synthesized move events (confirmed via automated
  // browser testing: the drag fell through to the page's own text
  // selection instead of the button once the pointer left its rect).
  // Document-level listeners keep tracking regardless of what's under the
  // cursor, the standard robust pattern for this kind of drag.
  function onDragMove(e) {
    var d = dragRef.current;
    if (!d.active) return;
    var dx = e.clientX - d.startX, dy = e.clientY - d.startY;
    if (Math.abs(dx) > 3 || Math.abs(dy) > 3) d.moved = true;
    if (!d.moved) return; // stay put until past the click-vs-drag threshold
    var btnW = (btnRef.current && btnRef.current.offsetWidth) || 110;
    var btnH = (btnRef.current && btnRef.current.offsetHeight) || 34;
    var next = {
      right:  Math.min(Math.max(d.startRight - dx, 4), window.innerWidth - btnW - 4),
      bottom: Math.min(Math.max(d.startBottom - dy, 4), window.innerHeight - btnH - 4),
    };
    posRef.current = next;
    setPos(next);
  }
  function onDragEnd() {
    var d = dragRef.current;
    if (!d.active) return;
    d.active = false;
    setDragging(false);
    document.removeEventListener('mousemove', onDragMove);
    document.removeEventListener('mouseup', onDragEnd);
    document.removeEventListener('touchmove', onDragTouchMove);
    document.removeEventListener('touchend', onDragEnd);
    if (d.moved) {
      try { localStorage.setItem(_FEEDBACK_POS_KEY, JSON.stringify(posRef.current)); } catch (err) {}
    }
  }
  function onDragTouchMove(e) {
    if (e.touches && e.touches[0]) onDragMove({ clientX: e.touches[0].clientX, clientY: e.touches[0].clientY });
  }
  function beginDrag(clientX, clientY) {
    dragRef.current = {
      active: true, moved: false, startX: clientX, startY: clientY,
      startRight: posRef.current.right, startBottom: posRef.current.bottom,
    };
    setDragging(true);
    document.addEventListener('mousemove', onDragMove);
    document.addEventListener('mouseup', onDragEnd);
    document.addEventListener('touchmove', onDragTouchMove, { passive: false });
    document.addEventListener('touchend', onDragEnd);
  }
  function onDragMouseDown(e) {
    if (e.button !== 0) return; // left-click only
    e.preventDefault(); // avoid the page's own text-selection drag
    beginDrag(e.clientX, e.clientY);
  }
  function onDragTouchStart(e) {
    if (e.touches && e.touches[0]) beginDrag(e.touches[0].clientX, e.touches[0].clientY);
  }
  function handleButtonClick() {
    // A drag-release fires a click right after on most browsers — suppress
    // just that one so dragging the button doesn't also pop the panel open.
    if (dragRef.current.moved) { dragRef.current.moved = false; return; }
    setOpen(true); setSubmitted(false);
  }

  var env = demoMode ? 'quickstart-demo' : srvManaged ? 'freshstart' : 'quickstart-local';

  function handleClose() {
    setOpen(false); setRating(0); setComment(''); setEmail('');
    setCategory(''); setWantsResp(false); setConsent(false);
    setSubmitted(false); setHover(0);
  }

  function handleSubmit() {
    if (!rating && !comment.trim()) return;
    setSubmitting(true);
    fetch('/api/demo-feedback', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        session_id:         _SESSION_ID,
        page:               (pagePrefix || '') + (section || 'splash'),
        rating:             rating || null,
        category:           category || null,
        message:            comment.trim() || null,
        email:              email.trim() || null,
        wants_response:     wantsResp,
        consent_to_contact: consent,
        persona:            persona || null,
        env:                env,
        viewport:           window.innerWidth + 'x' + window.innerHeight,
        locale:             navigator.language || null,
      }),
    }).then(function() {
      setSubmitted(true);
      setTimeout(handleClose, 2000);
    }).catch(function() {
      setSubmitting(false);
    }).finally(function() {
      setSubmitting(false);
    });
  }

  var floatingBtn = React.createElement('button', {
    ref: btnRef,
    onClick: handleButtonClick,
    onMouseDown: onDragMouseDown,
    onTouchStart: onDragTouchStart,
    title: 'Share your feedback — drag to move',
    style: { position: 'fixed', bottom: pos.bottom, right: pos.right, zIndex: 900, background: 'var(--accent)', color: '#fff',
             border: 'none', borderRadius: 20, padding: '7px 15px', fontSize: 12, fontWeight: 600,
             cursor: dragging ? 'grabbing' : 'grab', boxShadow: '0 2px 8px rgba(0,0,0,0.3)', letterSpacing: '0.02em',
             touchAction: 'none', userSelect: 'none' }
  }, '💬 Feedback');

  if (!open) return floatingBtn;

  // Open the feedback panel near wherever the button currently is, rather
  // than always assuming bottom-right — otherwise a button dragged to the
  // top-left would still pop its panel up on the opposite side of the screen.
  var nearLeft = pos.right > window.innerWidth / 2;
  var nearTop = pos.bottom > window.innerHeight / 2;

  var stars = [1,2,3,4,5].map(function(n) {
    var active = (hover || rating) >= n;
    return React.createElement('span', { key: n,
      onClick: function() { setRating(n); },
      onMouseEnter: function() { setHover(n); }, onMouseLeave: function() { setHover(0); },
      style: { fontSize: 26, cursor: 'pointer', color: active ? '#f59e0b' : 'var(--dim)', lineHeight: 1 }
    }, active ? '★' : '☆');
  });

  var inp = { width: '100%', boxSizing: 'border-box', background: 'var(--bg)', border: '1px solid var(--border)',
              borderRadius: 6, padding: '7px 9px', color: 'var(--text)', fontSize: 12, fontFamily: 'inherit', outline: 'none' };
  var chkRow = { display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, color: 'var(--muted)', marginBottom: 6 };
  var canSubmit = !submitting && (rating > 0 || comment.trim().length > 0);

  return React.createElement(React.Fragment, null, floatingBtn,
    React.createElement('div', {
      onClick: function(e) { if (e.target === e.currentTarget) handleClose(); },
      style: { position: 'fixed', inset: 0, zIndex: 1000, background: 'rgba(0,0,0,0.45)',
               display: 'flex', alignItems: nearTop ? 'flex-start' : 'flex-end',
               justifyContent: nearLeft ? 'flex-start' : 'flex-end', padding: 24 }
    },
      React.createElement('div', { style: { background: 'var(--surface,var(--card))', border: '1px solid var(--border)',
          borderRadius: 12, padding: '22px 26px', width: 360, boxShadow: '0 8px 32px rgba(0,0,0,0.3)' } },
        submitted
          ? React.createElement('div', { style: { textAlign: 'center', padding: '16px 0', color: 'var(--accent)', fontSize: 15, fontWeight: 600 } },
              '✓ Thank you for your feedback!')
          : React.createElement(React.Fragment, null,
              React.createElement('div', { style: { fontWeight: 700, fontSize: 14, marginBottom: 4 } }, 'Share your feedback'),
              React.createElement('div', { style: { fontSize: 11, color: 'var(--muted)', marginBottom: 12 } },
                'Page: ', React.createElement('span', { style: { color: 'var(--text)', fontFamily: 'ui-monospace,monospace', fontSize: 10 } }, (pagePrefix || '') + (section || 'splash'))),
              React.createElement('div', { style: { display: 'flex', gap: 3, marginBottom: 10 } }, ...stars),
              React.createElement('select', { value: category, onChange: function(e) { setCategory(e.target.value); },
                style: Object.assign({}, inp, { marginBottom: 8 }) },
                React.createElement('option', { value: '' }, 'Category (optional)'),
                ['Bug', 'Confusing', 'Suggestion', 'Praise'].map(function(c) {
                  return React.createElement('option', { key: c, value: c.toLowerCase() }, c); })
              ),
              React.createElement('textarea', { placeholder: "What's on your mind?", value: comment,
                onChange: function(e) { setComment(e.target.value); }, rows: 3,
                style: Object.assign({}, inp, { resize: 'vertical', marginBottom: 8 }) }),
              React.createElement('input', { type: 'email', placeholder: 'Email for follow-up (optional)',
                value: email, onChange: function(e) { setEmail(e.target.value); },
                style: Object.assign({}, inp, { marginBottom: 10 }) }),
              React.createElement('div', { style: chkRow },
                React.createElement('input', { type: 'checkbox', checked: wantsResp, onChange: function(e) { setWantsResp(e.target.checked); } }),
                'I\'d like a response'),
              React.createElement('div', { style: Object.assign({}, chkRow, { marginBottom: 14 }) },
                React.createElement('input', { type: 'checkbox', checked: consent, onChange: function(e) { setConsent(e.target.checked); } }),
                'OK to contact me about this feedback'),
              React.createElement('div', { style: { display: 'flex', gap: 8, justifyContent: 'flex-end' } },
                React.createElement('button', { onClick: handleClose, style: { padding: '6px 14px', borderRadius: 6, border: '1px solid var(--border)', background: 'transparent', color: 'var(--text)', cursor: 'pointer', fontSize: 12 } }, 'Cancel'),
                React.createElement('button', { onClick: handleSubmit, disabled: !canSubmit, style: { padding: '6px 14px', borderRadius: 6, border: 'none', background: 'var(--accent)', color: '#fff', cursor: canSubmit ? 'pointer' : 'default', opacity: canSubmit ? 1 : 0.45, fontSize: 12, fontWeight: 600 } },
                  submitting ? 'Sending…' : 'Send')
              )
            )
      )
    )
  );
}

/* ──────────────────────────────────────────────────────────────────────────
 * AppHeader — the shared app bar, React flavour. Same markup/classes as the
 * plain-JS bar in static/app-bar.js (which must be loaded in <head>: it owns
 * the CSS and the theme state). Layout, identical on every page:
 *
 *   [⌂ Portal] | [icon] Title  subtitle   {children}   {extras} [identity] [theme]
 *
 * The Portal link is unconditional. `identity` comes from appBarIdentity({
 * activePersona, authUser, srvManaged }) — or null to show none. `children`
 * is the page's own navigation/search (middle slot); `extras` are page
 * buttons that belong on the right (Connect, Switch user, ⭐ favorite, ...).
 * The floating 💬 Feedback button stays separate (FeedbackButton).
 * ────────────────────────────────────────────────────────────────────────── */
function appBarIdentity(input) {
  return window.EgeriaAppBar ? window.EgeriaAppBar.identityFor(input) : null;
}

// [theme, setTheme] backed by the one shared 'egeria-theme' key; re-renders on
// changes made by any toggle (or another tab).
function useEgeriaTheme() {
  var bar = window.EgeriaAppBar;
  var st = React.useState(function() { return bar ? bar.getTheme() : 'dark'; });
  React.useEffect(function() { return bar ? bar.onThemeChange(st[1]) : undefined; }, []);
  return [st[0], function(t) {
    var next = typeof t === 'function' ? t(bar ? bar.getTheme() : st[0]) : t;
    if (bar) bar.setTheme(next); else st[1](next);
  }];
}

function ThemeToggle() {
  var th = useEgeriaTheme(), theme = th[0], setTheme = th[1];
  var bar = window.EgeriaAppBar;
  return React.createElement('button', {
    type: 'button', className: 'eg-theme-btn',
    onClick: function() { setTheme(theme === 'light' ? 'dark' : 'light'); },
    title: bar ? bar.themeTitle(theme) : '',
  }, bar ? bar.themeLabel(theme) : (theme === 'light' ? '☾ Dark' : '☀ Light'));
}

function IdentityBadge({ identity }) {
  if (!identity) return null;
  var text = (identity.kind === 'user' ? '👤 ' : '🎭 ') + identity.label;
  var cls = 'eg-id eg-id-' + identity.kind;
  if (identity.kind === 'user') return React.createElement('span', { className: cls, title: identity.title || '' }, text);
  return React.createElement('a', { className: cls, title: identity.title || '',
    href: window.EgeriaAppBar ? window.EgeriaAppBar.PICK_PERSONA_URL : '/portal' }, text);
}

// The "Promise / Memento" (forLineage) data-scope switch, in the app bar instead of
// floating over the page (where it collided with the Feedback button). Only on pages
// that opt in with window.EGERIA_FOR_LINEAGE; hidden while
// egeriaForLineageToggleVisible(false) says the current view doesn't use it.
function ForLineageToggle() {
  var vis = React.useState(window.EGERIA_FOR_LINEAGE_VISIBLE !== false);
  React.useEffect(function() {
    window.EGERIA_FOR_LINEAGE_IN_HEADER = true;
    var stray = document.getElementById('egeria-for-lineage-toggle');
    if (stray) stray.remove();
    function h(e) { vis[1](e.detail.show); }
    window.addEventListener('egeria-for-lineage-visible', h);
    return function() { window.removeEventListener('egeria-for-lineage-visible', h); };
  }, []);
  if (!window.EGERIA_FOR_LINEAGE || !vis[0]) return null;
  return React.createElement('label', { className: 'eg-forlineage',
      title: 'Include elements classified as Promise or Memento, which Egeria hides by default (forLineage)' },
    React.createElement('input', { type: 'checkbox', defaultChecked: egeriaForLineageOn(),
      onChange: function(e) { egeriaForLineageSet(e.target.checked); } }),
    'Promise / Memento');
}

function AppHeader({ icon, logo, title, subtitle, onTitleClick, identity, extras, children }) {
  var h = React.createElement;
  return h('header', { className: 'eg-appbar' },
    h('a', { className: 'eg-portal', href: '/portal', title: 'Back to the Portal' }, '⌂ Portal'),
    h('span', { className: 'eg-sep' }),
    h('div', { className: 'eg-app', onClick: onTitleClick, style: onTitleClick ? { cursor: 'pointer' } : undefined },
      logo ? h('span', { className: 'eg-app-icon' }, h('img', { src: logo, alt: '' }))
           : icon ? h('span', { className: 'eg-app-icon' }, icon) : null,
      h('span', { className: 'eg-app-title' }, title),
      subtitle ? h('span', { className: 'eg-app-sub' }, subtitle) : null),
    h('div', { className: 'eg-appbar-middle' }, children),
    h('div', { className: 'eg-appbar-right' },
      h(ForLineageToggle, null),
      extras,
      h(IdentityBadge, { identity: identity }),
      h(ThemeToggle, null)));
}

/* ──────────────────────────────────────────────────────────────────────────
 * Credential context — provides Egeria connection params (or a token) to all
 * child components without prop-drilling. Both SPAs wrap their tree in
 * CredContext.Provider value={creds}; shared components read it via useContext
 * and pass it to egeriaFetch. (Was previously Explorer-only; the Tech Catalog
 * prop-drilled instead — unified here so credential handling is identical.)
 * ────────────────────────────────────────────────────────────────────────── */
// Plain-DOM pages (Overview) load this file without React. A top-level
// React call there threw and stopped the rest of this file from running, so
// guard the two contexts; nothing on those pages renders React components.
var CredContext = (typeof React !== 'undefined') ? React.createContext({ url: '', server: '', userId: '', password: '' }) : null;

// PersonaContext — the active persona/user ID for the favorites API (null if unknown).
// Set by each SPA's App via PersonaContext.Provider and read by detail panels.
var PersonaContext = (typeof React !== 'undefined') ? React.createContext(null) : null;

// AsOfContext — the As-of slider's point in time (ISO string), or null for "now". Every view that renders a
// TimeSlider provides it (AsOfContext.Provider value={asOfTime}); the shared secondary widgets read it, so a
// widget added to such a view later follows the slider without any prop threading:
//   MermaidSection, AssignedElementsSection, RawJsonViewer -> add as_of_time to their request, refetch on change
//   EgeriaFeedbackWidget, EgeriaCommentsSection            -> stay current, and say so ("current — not as of …")
var AsOfContext = (typeof React !== 'undefined') ? React.createContext(null) : null;

function useAsOf() {
  return AsOfContext ? React.useContext(AsOfContext) : null;
}

// "&as_of_time=…" / "?as_of_time=…" for a set time, "" for now (so a "now" request is byte-identical to before).
function asOfParam(asOf, sep) {
  return asOf ? (sep || '?') + 'as_of_time=' + encodeURIComponent(asOf) : '';
}

function asOfLabel(asOf) {
  try { return new Date(asOf).toLocaleString(); } catch (e) { return String(asOf); }
}

// The small "current — not as of <time>" note for widgets that show live reactions inside a past view.
function CurrentNotAsOfNote() {
  var asOf = useAsOf();
  if (!asOf) return null;
  return React.createElement('span', {
    title: 'Likes, ratings and comments are always shown as they are now; the As-of slider does not apply to them.',
    style: { fontSize: 10, color: 'var(--dim)', fontStyle: 'italic', marginLeft: 6 }
  }, 'current — not as of ' + asOfLabel(asOf));
}

/* Single lazy-loading diagram panel. fetchUrl is called on first open; label
 * appears in the header. field: which key to read from the JSON response
 * (default 'mermaidGraph'). Reads creds from CredContext + uses egeriaFetch so
 * the call is token-aware in every auth mode. Canonical = the Explorer version. */
function DiagramPanel({ fetchUrl, label, buttonLabel, field }) {
  const [code, setCode]       = React.useState(null);   // null=unfetched, ''=empty, string=content
  const [loading, setLoading] = React.useState(false);
  const [visible, setVisible] = React.useState(false);
  const creds = React.useContext(CredContext);

  var btnStyle = { fontSize: 12, padding: '3px 10px', borderRadius: 4, border: '1px solid var(--border)', background: 'rgba(96,165,250,.08)', color: 'var(--accent)', cursor: 'pointer' };
  var readField = field || 'mermaidGraph';

  function toggle() {
    if (code === null && !loading) {
      setLoading(true);
      setVisible(true);
      egeriaFetch(fetchUrl, creds)
        .then(function(r) { return r.ok ? r.json() : null; })
        .then(function(data) {
          var val = data && (data.graphs && data.graphs[readField]) ? data.graphs[readField]
                  : data && data[readField] ? data[readField] : '';
          setCode(val); setLoading(false);
        })
        .catch(function() { setCode(''); setLoading(false); });
    } else {
      setVisible(function(v) { return !v; });
    }
  }

  var btnLabel = visible ? ('▦ Hide ' + label) : (code !== null ? ('▦ Show ' + label) : buttonLabel);

  return React.createElement('div', { style: { margin: '4px 0' } },
    React.createElement('button', { onClick: toggle, style: btnStyle }, btnLabel),
    visible && loading && React.createElement('div', { style: { fontSize: 11, color: 'var(--dim)', padding: '6px 0' } }, 'Loading diagram…'),
    visible && !loading && code === '' && React.createElement('div', { style: { fontSize: 11, color: 'var(--dim)', padding: '4px 0' } }, 'No diagram available for this element.'),
    visible && !loading && code && React.createElement(MermaidDiagram, { code: code })
  );
}

/* Every diagram for any element GUID, as one chip bar (see GraphTabs): Context first, then Action and
 * Activity (Egeria 6.3 moved those relationships out of the context graph), then whatever else the element
 * carries, and the Anchored graph. The element is fetched ONCE, when the chip bar first loads (a deep
 * context walk is costly, so it stays on demand): the Context chip loads it and the other chips then
 * appear. The Anchored graph is its own, costlier read and loads only when its chip is chosen. */
function MermaidSection({ guid, data }) {
  var creds = React.useContext(CredContext);
  var asOf = useAsOf();                                                   // the view's As-of slider (null = now)
  var _g = React.useState(null), graphs = _g[0], setGraphs = _g[1];        // null = not loaded yet
  var _b = React.useState(false), busy = _b[0], setBusy = _b[1];
  var _o = React.useState(false), open = _o[0], setOpen = _o[1];
  var _a = React.useState(false), absent = _a[0], setAbsent = _a[1];       // 404 at a past time
  // A new element or a new time: drop what was loaded (it described another element or another time).
  React.useEffect(function() { setGraphs(null); setBusy(false); setOpen(false); setAbsent(false); }, [guid, asOf]);
  if (!guid) return null;
  var btnStyle = { fontSize: 12, padding: '3px 10px', borderRadius: 4, border: '1px solid var(--border)', background: 'rgba(96,165,250,.08)', color: 'var(--accent)', cursor: 'pointer' };
  function loadAll() {
    setOpen(true);
    if (graphs !== null || busy) return;
    setBusy(true);
    egeriaFetch('/api/mermaid/' + encodeURIComponent(guid) + asOfParam(asOf), creds)
      .then(function(r) {
        if (r.status === 404 && asOf) { setAbsent(true); return null; }   // did not exist yet at that time
        return r.ok ? r.json() : null;
      })
      .then(function(d) { setGraphs((d && d.graphs) || (d && d.mermaidGraph ? { mermaidGraph: d.mermaidGraph } : {})); setBusy(false); })
      .catch(function() { setGraphs({}); setBusy(false); });
  }
  var extra = [{
    key: '__anchored', label: 'Anchored Graph',
    load: function() {
      return egeriaFetch('/api/mermaid/' + encodeURIComponent(guid) + '/anchored' + asOfParam(asOf), creds)
        .then(function(r) { return r.ok ? r.json() : null; })
        .then(function(d) { return (d && d.mermaidGraph) || ''; });
    }
  }];
  // the element's own anchor graph, if it came back, would duplicate the Anchored chip: leave it to that chip
  var shown = {};
  // `data` is the host pane's own element, whose diagram keys AvailableMermaidDiagrams already offers: do not
  // list the same diagram twice.
  Object.keys(graphs || {}).forEach(function(k) {
    if (k === 'anchorMermaidGraph') return;
    if (k !== 'mermaidGraph' && data && typeof data[k] === 'string' && data[k].trim()) return;
    shown[k] = graphs[k];
  });
  return React.createElement('div', { style: { margin: '8px 0' } },
    !open && React.createElement('button', { onClick: loadAll, style: btnStyle }, '▦ Load Diagrams (context, action, activity, anchored…)'),
    open && busy && React.createElement('div', { style: { fontSize: 11, color: 'var(--dim)', padding: '6px 0' } }, 'Loading diagrams…'),
    open && absent && !busy && React.createElement('div', { style: { fontSize: 11, color: 'var(--dim)', padding: '6px 0' } }, 'This element did not exist at ' + asOfLabel(asOf) + ', so it has no diagrams then.'),
    open && graphs !== null && !busy && !absent && React.createElement(GraphTabs, { graphs: shown, extra: extra, initial: shown.mermaidGraph ? 'mermaidGraph' : null })
  );
}

/* The status of a link to a glossary term or data class (semantic_links.py's link_facts). A confirmed link is shown
 * plainly. A withdrawn one is never counted as assigned. A link with no status is said once above the list, by
 * LinksWithoutStatus, not on every row. */
var _LINK_STATUS_WORDS = { VALIDATED: 'Confirmed', DISCOVERED: 'Discovered', PROPOSED: 'Proposed', IMPORTED: 'Imported',
  DEPRECATED: 'Deprecated', OBSOLETE: 'Obsolete' };
function linkState(item) { return (item && item.link && item.link.state) || 'not_recorded'; }
function linksThatCount(items) { return (items || []).filter(function(x) { return linkState(x) !== 'withdrawn'; }); }
function linksWithdrawn(items) { return (items || []).filter(function(x) { return linkState(x) === 'withdrawn'; }); }
// "Proposed, confidence 80%, steward erinoverview, last changed by peterprofile on 12/24/2026"
function linkFactsText(item) {
  var l = (item && item.link) || {}, d = l.at ? new Date(l.at) : null;
  var when = d && !isNaN(d) ? ' on ' + d.toLocaleDateString() : '';
  return (_LINK_STATUS_WORDS[l.status] || 'Linked') + (l.confidence !== undefined ? ', confidence ' + l.confidence + '%' : '')
    + (l.steward ? ', steward ' + l.steward : '') + (l.by || when ? ', last changed' + (l.by ? ' by ' + l.by : '') + when : '');
}
function LinkMark({ item }) {
  var words = { not_confirmed: 'not confirmed', other: 'other' }[linkState(item)];
  return words ? React.createElement('span', { title: linkFactsText(item), style: { fontSize: 10, color: words === 'other' ? 'var(--dim)' : '#fbbf24', flexShrink: 0 } }, words) : null;
}
function linksWithoutStatusText(items) {
  var all = linksThatCount(items), n = all.filter(function(x) { return linkState(x) === 'not_recorded'; }).length;
  return n === 0 ? null : 'Status not recorded in Egeria for ' + (n === all.length ? (n === 1 ? 'this link' : 'these ' + n.toLocaleString() + ' links')
    : n.toLocaleString() + ' of these ' + all.length.toLocaleString() + ' links') + '.';
}
function LinksWithoutStatus({ items }) {
  var words = linksWithoutStatusText(items);
  return words && React.createElement('div', { style: { fontSize: 11, color: 'var(--dim)', marginBottom: 6 } }, words);
}

/* Reverse SemanticAssignment lookup for a glossary term: "which physical and
 * logical elements are assigned this term?" — split into two groups server-
 * side (glossary_handler.py's /assigned-elements, backed by semantic_links.py)
 * so a schema column and a Data Design DataField that mean the same thing
 * show up together here, even though they live in different apps/tabs.
 * Click-to-load, same convention as DiagramPanel above. */
function AssignedElementsSection({ termGuid, onNavigateToElement, isElementLinkable }) {
  const [data, setData]       = React.useState(null);
  const [loading, setLoading] = React.useState(false);
  const [visible, setVisible] = React.useState(false);
  const [failed, setFailed]   = React.useState(false);
  const creds = React.useContext(CredContext);
  const asOf = useAsOf();                                   // the view's As-of slider (null = now)
  var btnStyle = { fontSize: 12, padding: '3px 10px', borderRadius: 4, border: '1px solid var(--border)', background: 'rgba(96,165,250,.08)', color: 'var(--accent)', cursor: 'pointer' };

  // A new term or a new time: what was loaded described another term or another time.
  React.useEffect(function() { setData(null); setLoading(false); setVisible(false); setFailed(false); }, [termGuid, asOf]);

  function toggle() {
    if (data === null && !loading) {
      setLoading(true); setVisible(true); setFailed(false);
      egeriaFetch('/api/glossary/term/' + encodeURIComponent(termGuid) + '/assigned-elements' + asOfParam(asOf), creds)
        .then(function(r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
        .then(function(j) { setData(j || { physical: [], logical: [], other: [], total: 0 }); setLoading(false); })
        // a failed lookup is not "nothing is assigned": say it failed
        .catch(function() { setFailed(true); setLoading(false); });
    } else {
      setVisible(function(v) { return !v; });
    }
  }

  var btnLabel = visible ? '▦ Hide assigned elements'
               : (data !== null ? '▦ Show assigned elements' : '▦ Where is this used? (physical & logical elements)');

  function renderGroup(title, items) {
    if (!items || !items.length) return null;
    return React.createElement('div', { style: { marginBottom: 10 } },
      React.createElement('div', { style: { fontSize: 11, color: 'var(--muted)', fontWeight: 600, marginBottom: 4 } }, title + ' (' + items.length + ')'),
      items.map(function(el) {
        var linkable = onNavigateToElement && isElementLinkable && isElementLinkable(el);
        return React.createElement('div', { key: el.guid, style: { display: 'flex', alignItems: 'center', gap: 6, padding: '3px 0', borderTop: '1px solid var(--border)' } },
          React.createElement('span', { style: { flex: 1, fontSize: 12, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }, title: el.qualifiedName || el.guid }, el.displayName || el.qualifiedName || el.guid),
          React.createElement(LinkMark, { item: el }),
          el.typeName && React.createElement('span', { style: { fontSize: 10, color: 'var(--dim)', flexShrink: 0 } }, el.typeName),
          linkable && React.createElement('button', { onClick: function() { onNavigateToElement(el); }, style: { fontSize: 11, padding: '2px 8px', borderRadius: 4, border: '1px solid rgba(96,165,250,.4)', background: 'rgba(96,165,250,.08)', color: 'var(--accent)', cursor: 'pointer' } }, 'View →')
        );
      })
    );
  }

  return React.createElement('div', { style: { margin: '4px 0 12px' } },
    React.createElement('button', { onClick: toggle, style: btnStyle }, btnLabel),
    visible && loading && React.createElement('div', { style: { fontSize: 11, color: 'var(--dim)', padding: '6px 0' } }, 'Looking up assigned elements…'),
    visible && !loading && failed && React.createElement('div', { style: { fontSize: 11, color: '#f87171', padding: '4px 0' } }, 'Could not look up the assigned elements. ', React.createElement('a', { href: '#', onClick: function(e) { e.preventDefault(); setVisible(false); toggle(); } }, 'Try again')),
    // capped: the assignment read stopped at readLimit, so the list is a lower bound and an empty one means
    // "none in the part that was read" -- never shown as complete.
    visible && !loading && data && data.capped && React.createElement('div', { style: { fontSize: 11, color: '#fbbf24', padding: '4px 0' } },
      'At least ' + data.total + ' — the assignment read stopped at ' + (data.readLimit || 5000).toLocaleString() + ', so more may exist.'),
    visible && !loading && data && data.total === 0 && !data.capped && React.createElement('div', { style: { fontSize: 11, color: 'var(--dim)', padding: '4px 0' } }, asOf ? 'No physical or logical elements were assigned this term at ' + asOfLabel(asOf) + '.' : 'No physical or logical elements are assigned this term yet.'),
    visible && !loading && data && (data.total > 0 || (data.withdrawn || []).length > 0) && React.createElement('div', { style: { marginTop: 8 } },
      React.createElement(LinksWithoutStatus, { items: [].concat(data.physical || [], data.logical || [], data.other || []) }),
      renderGroup('Physical elements', data.physical),
      renderGroup('Logical elements', data.logical),
      renderGroup('Other', data.other),
      renderGroup('Withdrawn, no longer assigned', data.withdrawn)
    )
  );
}

/* ──────────────────────────────────────────────────────────────────────────
 * Glossary detail panes — shared by both SPAs. Visual design = the Tech
 * Catalog's (Properties / Classifications section headers + cards). The folder
 * pane carries the MermaidSection context graph (previously Explorer-only). The
 * term pane takes optional cross-link callbacks — onNavigateToTerm always;
 * onNavigateToDataDesign / onNavigateToElement render only when the host SPA
 * provides them, plus an injected isElementLinkable(item) predicate (each SPA
 * decides what it can route to). Depends on shared _glsBadge / MermaidSection /
 * renderMd / EgeriaFeedbackWidget / EgeriaCommentsSection; CSS var --classif.
 * ────────────────────────────────────────────────────────────────────────── */
var _glsBadge = { display: 'inline-block', fontSize: 10, fontWeight: 600, padding: '1px 7px', borderRadius: 10, border: '0.5px solid rgba(96,165,250,.3)', background: 'rgba(96,165,250,.1)', color: 'var(--accent)' };

function GlossaryFolderDetail({ folder }) {
  if (!folder) return null;
  var sHdr = { fontSize: 11, fontWeight: 700, letterSpacing: '0.07em', textTransform: 'uppercase', color: 'var(--accent)', marginBottom: 8, marginTop: 20 };
  return React.createElement('div', { style: { padding: '20px 24px', overflowY: 'auto', height: '100%' } },
    React.createElement('div', { style: { display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 } },
      React.createElement('div', { style: { fontSize: 18, fontWeight: 700, color: 'var(--text)', flex: 1 } }, folder.displayName || folder.qualifiedName),
      React.createElement('span', { style: _glsBadge }, 'Folder'),
      React.createElement(HeaderInfoButton, { header: folder._header }),
      React.createElement(CopyJsonButton, { data: folder })
    ),
    folder.description && React.createElement('p', { style: { fontSize: 13, lineHeight: 1.6, marginBottom: 16, color: 'var(--muted)' } }, folder.description),
    React.createElement('div', null,
      React.createElement('div', { style: sHdr }, 'Properties'),
      React.createElement(GenericPropertiesTable, { item: folder, priority: ['description'] })
    ),
    // Classifications (foldable) + "Copy raw JSON" debug affordance — see
    // GlossaryTermDetail's identical switch for why (Dan's catch, 2026-08-18).
    React.createElement(ClassificationsAndRawJson, { item: folder }),
    // A CollectionFolder is a Collection — surface its context/anchored graphs.
    React.createElement(MermaidSection, { guid: folder.guid })
  );
}

function GlossaryDetail({ glossary }) {
  if (!glossary) return null;
  var sHdr   = { fontSize: 11, fontWeight: 700, letterSpacing: '0.07em', textTransform: 'uppercase', color: 'var(--accent)', marginBottom: 8, marginTop: 20 };
  return React.createElement('div', { style: { padding: '20px 24px', overflowY: 'auto', height: '100%' } },
    React.createElement('div', { style: { display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 } },
      React.createElement('h2', { style: { fontSize: 18, fontWeight: 700, margin: 0, color: 'var(--text)', flex: 1 } }, glossary.displayName || glossary.qualifiedName || glossary.guid),
      React.createElement('span', { style: _glsBadge }, 'Glossary'),
      React.createElement(HeaderInfoButton, { header: glossary._header }),
      React.createElement(CopyJsonButton, { data: glossary })
    ),
    glossary.description && React.createElement('p', { style: { fontSize: 13, color: 'var(--muted)', lineHeight: 1.6, margin: '0 0 16px' } }, glossary.description),
    React.createElement('div', null,
      React.createElement('div', { style: sHdr }, 'Properties'),
      React.createElement(GenericPropertiesTable, { item: glossary, priority: ['description'] })
    ),
    // Classifications (foldable) + "Copy raw JSON" debug affordance — see
    // GlossaryTermDetail's identical switch for why (Dan's catch, 2026-08-18).
    React.createElement(ClassificationsAndRawJson, { item: glossary }),
    React.createElement(MermaidSection, { guid: glossary.guid })
  );
}

function GlossaryTermDetail({ term, onNavigateToTerm, onNavigateToDataDesign, onNavigateToElement, isElementLinkable }) {
  if (!term) return null;
  var personaId = React.useContext(PersonaContext);
  var sHdr   = { fontSize: 11, fontWeight: 700, letterSpacing: '0.07em', textTransform: 'uppercase', color: 'var(--accent)', marginBottom: 8, marginTop: 20 };
  var folderList = term.folders || [];
  var relGroups  = Object.entries(term.relationships || {}).filter(function(e) { return e[1].length > 0; });
  var relBtnStyle = { fontSize: 11, padding: '2px 8px', borderRadius: 4, border: '1px solid rgba(96,165,250,.4)', background: 'rgba(96,165,250,.08)', color: 'var(--accent)', cursor: 'pointer' };
  var ddBtnStyle  = { fontSize: 11, padding: '2px 8px', borderRadius: 4, border: '1px solid rgba(94,234,212,.4)', background: 'rgba(94,234,212,.1)', color: '#5eead4', cursor: 'pointer' };
  var DD_TYPES = { DataField: true, DataStructure: true, DataSpec: true, DataGrain: true, DataClass: true };
  var termFavUrl = '/egeria-explorer?guid=' + encodeURIComponent(term.guid) + '#glossary';
  return React.createElement('div', { style: { padding: '20px 24px', overflowY: 'auto', height: '100%' } },
    React.createElement('div', { style: { display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4, flexWrap: 'wrap' } },
      React.createElement('div', { style: { fontSize: 18, fontWeight: 700, color: 'var(--text)' } }, term.displayName),
      term.isTemplateSubstitute && React.createElement('span', { style: Object.assign({}, _glsBadge, { background: 'rgba(245,158,11,.15)', color: '#fbbf24', border: '0.5px solid rgba(245,158,11,.4)' }) }, 'Template Substitute'),
      !term.isTemplateSubstitute && term.isSourcedFromTemplate && React.createElement('span', { style: Object.assign({}, _glsBadge, { background: 'rgba(245,158,11,.08)', color: '#fbbf24', border: '0.5px solid rgba(245,158,11,.25)' }) }, 'From Template'),
      React.createElement('div', { style: { marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 4 } },
        personaId && React.createElement(FavoriteButton, { app: 'type-explorer', section: 'glossary', label: term.displayName || term.qualifiedName, icon: '≡', url: termFavUrl, personaId: personaId }),
        React.createElement(EgeriaFeedbackWidget, { guid: term.guid })
      ),
      React.createElement(HeaderInfoButton, { header: term._header }),
      React.createElement(CopyJsonButton, { data: term })
    ),
    folderList.length > 0 && React.createElement('div', { style: { display: 'flex', flexWrap: 'wrap', gap: 4, marginBottom: 8, marginTop: 6 } },
      React.createElement('span', { style: { fontSize: 11, color: 'var(--dim)', marginRight: 4 } }, 'Folders:'),
      folderList.map(function(f) { return React.createElement('span', { key: f.guid, style: Object.assign({}, _glsBadge, { background: 'rgba(99,102,241,.1)', color: '#818cf8', border: '0.5px solid rgba(99,102,241,.25)' }) }, f.displayName || f.guid); })
    ),
    term.description && React.createElement('div', { style: { fontSize: 13, marginBottom: 16, color: 'var(--text)' } }, renderMd(term.description)),
    React.createElement(MermaidSection, { guid: term.guid }),
    React.createElement('div', null,
      React.createElement('div', { style: sHdr }, 'Properties'),
      React.createElement(GenericPropertiesTable, { item: term, skip: ['description', 'folders', 'isTemplateSubstitute', 'isSourcedFromTemplate'], renderValue: function(key, val) { return renderMd(val); } })
    ),
    // Classifications (foldable) + "Copy raw JSON" debug affordance — was a
    // hand-rolled always-open block here; switched to the shared component
    // both to pick up RawJsonViewer (missing from Glossary entirely until
    // now, Dan's catch 2026-08-18 — BACKLOG.md already flagged this as a
    // known gap since the 2026-07-22 rollout) and because PrimeWord/
    // ClassWord/Modifier classifications only became visible at all once
    // glossary_handler.py's _extract_classifications learned to also read
    // list-valued header keys like glossaryTermKinds, not just individually
    // named ElementClassification keys (see that function's own docstring).
    React.createElement(ClassificationsAndRawJson, { item: term }),
    React.createElement('div', { style: { marginTop: 16, paddingTop: 12, borderTop: '1px solid var(--border)' } },
      React.createElement('div', { style: sHdr }, 'Assigned Elements'),
      React.createElement(AssignedElementsSection, { termGuid: term.guid, onNavigateToElement: onNavigateToElement, isElementLinkable: isElementLinkable })
    ),
    relGroups.length > 0 && React.createElement('div', { style: { marginTop: 16, paddingTop: 12, borderTop: '1px solid var(--border)' } },
      React.createElement('div', { style: sHdr }, 'Relationships'),
      relGroups.map(function(entry) {
        var label = entry[0], items = entry[1];
        return React.createElement('div', { key: label, style: { marginBottom: 12 } },
          React.createElement('div', { style: { fontSize: 11, color: 'var(--muted)', fontWeight: 600, marginBottom: 4 } }, label),
          items.map(function(item) {
            var isDD   = DD_TYPES[item.typeName];
            var isTerm = !item.typeName || item.typeName === 'GlossaryTerm';
            var isGeneric = !isTerm && !isDD && onNavigateToElement && isElementLinkable && isElementLinkable(item);
            return React.createElement('div', { key: item.guid, style: { display: 'flex', alignItems: 'center', gap: 6, padding: '3px 0', borderTop: '1px solid var(--border)' } },
              React.createElement('span', { style: { flex: 1, fontSize: 12, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }, title: item.qualifiedName || item.guid }, item.displayName || item.qualifiedName || item.guid),
              item.typeName && !isTerm && React.createElement('span', { style: { fontSize: 10, color: 'var(--dim)', flexShrink: 0 } }, item.typeName),
              isTerm    && onNavigateToTerm       && React.createElement('button', { onClick: function() { onNavigateToTerm(item.guid); },                       style: relBtnStyle }, 'View →'),
              isDD      && onNavigateToDataDesign && React.createElement('button', { onClick: function() { onNavigateToDataDesign(item.typeName, item.guid); }, style: ddBtnStyle  }, 'View in Data Design →'),
              isGeneric                           && React.createElement('button', { onClick: function() { onNavigateToElement(item); },                         style: relBtnStyle }, 'View →')
            );
          })
        );
      })
    ),
    React.createElement(EgeriaCommentsSection, { guid: term.guid })
  );
}

/* ───────────────────────────────────────────────────────────────────────────
 * Tabular data preview modal (resizable cols, filter, sort, paging). Shared by
 * the Explorer's Digital Products (TabularDataSet) and the Tech Catalog's file
 * Data Assets (TC-13). Caller passes a `fetchUrl` that returns {columns, rows,
 * has_more}; egeriaFetch adds creds/token. `name` is the display label.
 * ─────────────────────────────────────────────────────────────────────────── */
function TabularPreviewModal({ fetchUrl, name, creds, onClose }) {
  var PAGE_SIZE = 100;
  var DEFAULT_COL_W = 150;
  var MIN_COL_W = 40;

  var _pageState     = React.useState(0),    page      = _pageState[0],     setPage      = _pageState[1];
  var _dataState     = React.useState(null), tableData = _dataState[0],     setTableData = _dataState[1];
  var _loadState     = React.useState(true), loading   = _loadState[0],     setLoading   = _loadState[1];
  var _errState      = React.useState(''),   errMsg    = _errState[0],      setErrMsg    = _errState[1];
  var _colWState     = React.useState(null), colWidths = _colWState[0],     setColWidths = _colWState[1];
  var _draggingState = React.useState(false),isDragging= _draggingState[0], setIsDragging= _draggingState[1];
  var dragRef = React.useRef(null); // { colIdx, startX, startW }
  var _filterState = React.useState(''),   filterText = _filterState[0], setFilterText = _filterState[1];
  var _sortState   = React.useState(null), sortState  = _sortState[0],   setSortState  = _sortState[1];

  React.useEffect(function() {
    setLoading(true); setErrMsg(''); setColWidths(null);
    var params = new URLSearchParams({ start_from_row: page * PAGE_SIZE, max_row_count: PAGE_SIZE });
    // egeriaFetch adds url/server/user_id + the X-Egeria-Token header (no password in the URL).
    egeriaFetch(fetchUrl + (fetchUrl.indexOf('?') === -1 ? '?' : '&') + params.toString(), creds)
      .then(function(r) { return r.json(); })
      .then(function(d) {
        setTableData(d);
        setLoading(false);
        if (d && d.columns && d.columns.length) {
          setColWidths(d.columns.map(function() { return DEFAULT_COL_W; }));
        }
      })
      .catch(function(e) { setErrMsg('Failed to load data: ' + e); setLoading(false); });
  }, [fetchUrl, page]);

  var columns = (tableData && tableData.columns) || [];
  var rows    = (tableData && tableData.rows)    || [];
  var hasMore = tableData && tableData.has_more;

  // Client-side filter + sort applied to the current page of rows
  var visRows = rows;
  if (filterText.trim()) {
    var q = filterText.trim().toLowerCase();
    visRows = visRows.filter(function(row) {
      var cells = Array.isArray(row) ? row : columns.map(function(c) { return row[c]; });
      return cells.some(function(cell) { return cell != null && String(cell).toLowerCase().indexOf(q) !== -1; });
    });
  }
  if (sortState) {
    var si = sortState.col, sd = sortState.dir;
    visRows = visRows.slice().sort(function(a, b) {
      var ca = Array.isArray(a) ? a[si] : a[columns[si]];
      var cb = Array.isArray(b) ? b[si] : b[columns[si]];
      var sa = ca == null ? '' : String(ca), sb = cb == null ? '' : String(cb);
      var n = (!isNaN(sa) && !isNaN(sb)) ? Number(sa) - Number(sb) : sa.localeCompare(sb);
      return sd === 'asc' ? n : -n;
    });
  }

  function toggleSort(idx) {
    setSortState(function(prev) {
      if (!prev || prev.col !== idx) return { col: idx, dir: 'asc' };
      if (prev.dir === 'asc') return { col: idx, dir: 'desc' };
      return null;
    });
  }

  var tableWidth = colWidths ? colWidths.reduce(function(s, w) { return s + w; }, 0) : undefined;

  function onResizeMouseDown(e, idx) {
    e.preventDefault();
    var startW = colWidths ? colWidths[idx] : DEFAULT_COL_W;
    dragRef.current = { colIdx: idx, startX: e.clientX, startW: startW };
    setIsDragging(true);

    function onMouseMove(ev) {
      if (!dragRef.current) return;
      var dx = ev.clientX - dragRef.current.startX;
      var newW = Math.max(MIN_COL_W, dragRef.current.startW + dx);
      setColWidths(function(prev) {
        var next = (prev || columns.map(function() { return DEFAULT_COL_W; })).slice();
        next[dragRef.current.colIdx] = newW;
        return next;
      });
    }
    function onMouseUp() {
      dragRef.current = null;
      setIsDragging(false);
      document.removeEventListener('mousemove', onMouseMove);
      document.removeEventListener('mouseup', onMouseUp);
    }
    document.addEventListener('mousemove', onMouseMove);
    document.addEventListener('mouseup', onMouseUp);
  }

  var thBase = { padding: '6px 12px', textAlign: 'left', borderBottom: '2px solid var(--border)',
                 color: 'var(--accent)', fontSize: 11, position: 'relative',
                 overflow: 'hidden', whiteSpace: 'nowrap', userSelect: 'none' };
  var tdBase = { padding: '4px 12px', borderBottom: '1px solid var(--border)',
                 borderRight: '1px dotted var(--border)',
                 overflow: 'hidden', whiteSpace: 'nowrap', textOverflow: 'ellipsis' };
  var handleStyle = { position: 'absolute', right: 0, top: 0, bottom: 0, width: 6,
                      cursor: 'col-resize', zIndex: 1,
                      borderRight: '2px dotted rgba(96,165,250,0.5)', boxSizing: 'border-box' };

  return React.createElement('div', {
    style: { position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.7)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000,
             cursor: isDragging ? 'col-resize' : undefined },
    onClick: function(e) { if (!isDragging && e.target === e.currentTarget) onClose(); }
  },
    React.createElement('div', { style: { background: 'var(--panel)', border: '1px solid var(--border)', borderRadius: 8, width: '90vw', minHeight: '60vh', maxHeight: '88vh', display: 'flex', flexDirection: 'column', overflow: 'hidden' } },
      // Header
      React.createElement('div', { style: { display: 'flex', alignItems: 'center', padding: '12px 20px', borderBottom: '1px solid var(--border)', gap: 12 } },
        React.createElement('div', { style: { flex: 1, fontWeight: 700, fontSize: 15 } }, '📊 Data Preview — ' + (name || 'data')),
        React.createElement('div', { style: { fontSize: 11, color: 'var(--dim)' } }, 'Page ' + (page + 1) + (tableData ? ' · ' + rows.length + ' rows' : '')),
        React.createElement('button', { onClick: onClose, style: { marginLeft: 8, padding: '4px 12px', borderRadius: 4, border: '1px solid var(--border)', background: 'transparent', color: 'var(--text)', cursor: 'pointer' } }, 'Close')
      ),
      // Filter bar
      !loading && columns.length > 0 && React.createElement('div', { style: { padding: '6px 20px', borderBottom: '1px solid var(--border)', display: 'flex', alignItems: 'center', gap: 8 } },
        React.createElement('input', {
          type: 'search', placeholder: 'Filter / search rows…', value: filterText,
          onChange: function(e) { setFilterText(e.target.value); },
          style: { flex: 1, fontSize: 12, padding: '4px 8px', borderRadius: 4, border: '1px solid var(--border)', background: 'var(--bg)', color: 'inherit', outline: 'none' }
        }),
        filterText && React.createElement('button', {
          onClick: function() { setFilterText(''); },
          style: { fontSize: 11, padding: '3px 8px', borderRadius: 4, border: '1px solid var(--border)', background: 'transparent', color: 'var(--dim)', cursor: 'pointer' }
        }, '✕ Clear')
      ),
      // Body
      React.createElement('div', { style: { overflowY: 'auto', overflowX: 'auto', flex: 1 } },
        loading ? React.createElement('div', { style: { padding: 40, textAlign: 'center', color: 'var(--dim)' } }, 'Loading…')
        : errMsg ? React.createElement('div', { style: { padding: 24, color: '#f87171' } }, errMsg)
        : columns.length === 0 ? React.createElement('div', { style: { padding: 24, color: 'var(--dim)' } }, 'No tabular data returned. The data set may be empty or the format unsupported.')
        : React.createElement('table', { 'data-no-col-resize': '', style: { tableLayout: 'fixed', borderCollapse: 'collapse', fontSize: 12, width: tableWidth ? tableWidth + 'px' : '100%', minWidth: '100%' } },
            React.createElement('colgroup', null,
              columns.map(function(col, i) {
                return React.createElement('col', { key: col, style: { width: (colWidths ? colWidths[i] : DEFAULT_COL_W) + 'px' } });
              })
            ),
            React.createElement('thead', { style: { position: 'sticky', top: 0, background: 'var(--panel)', zIndex: 2 } },
              React.createElement('tr', null,
                columns.map(function(col, i) {
                  var isSorted = sortState && sortState.col === i;
                  var sortIcon = isSorted ? (sortState.dir === 'asc' ? ' ↑' : ' ↓') : ' ↕';
                  return React.createElement('th', { key: col, style: Object.assign({}, thBase, { cursor: 'pointer' }),
                    onClick: function() { toggleSort(i); }
                  },
                    col + sortIcon,
                    React.createElement('div', {
                      style: handleStyle,
                      onMouseDown: function(e) { e.stopPropagation(); onResizeMouseDown(e, i); },
                      onMouseEnter: function(e) { e.currentTarget.style.borderRight = '2px solid var(--accent)'; },
                      onMouseLeave: function(e) { e.currentTarget.style.borderRight = '2px dotted rgba(96,165,250,0.5)'; },
                    })
                  );
                })
              )
            ),
            React.createElement('tbody', null,
              visRows.length === 0
                ? React.createElement('tr', null, React.createElement('td', { colSpan: columns.length, style: { padding: 24, textAlign: 'center', color: 'var(--dim)' } }, filterText.trim() ? 'No rows match the filter.' : 'No rows returned from the server.'))
                : visRows.map(function(row, i) {
                    var cells = Array.isArray(row) ? row : columns.map(function(c) { return row[c]; });
                    return React.createElement('tr', { key: i, style: { background: i % 2 ? 'rgba(255,255,255,0.02)' : 'transparent' } },
                      cells.map(function(cell, j) {
                        return React.createElement('td', { key: j, style: tdBase }, cell == null ? '' : String(cell));
                      })
                    );
                  })
            )
          )
      ),
      // Footer / paging
      React.createElement('div', { style: { display: 'flex', gap: 8, padding: '10px 20px', borderTop: '1px solid var(--border)', alignItems: 'center' } },
        React.createElement('button', { disabled: page === 0 || loading, onClick: function() { setPage(page - 1); }, style: { padding: '4px 14px', borderRadius: 4, border: '1px solid var(--border)', background: page === 0 ? 'transparent' : 'var(--hover)', color: page === 0 ? 'var(--dim)' : 'var(--text)', cursor: page === 0 ? 'not-allowed' : 'pointer' } }, '← Prev'),
        React.createElement('span', { style: { flex: 1, fontSize: 11, color: 'var(--dim)' } },
          'Rows ' + (page * PAGE_SIZE + 1) + '–' + (page * PAGE_SIZE + rows.length) +
          (filterText.trim() ? ' · ' + visRows.length + ' shown' : '') +
          (colWidths ? ' · drag edges to resize · click header to sort' : '')
        ),
        React.createElement('button', { disabled: !hasMore || loading, onClick: function() { setPage(page + 1); }, style: { padding: '4px 14px', borderRadius: 4, border: '1px solid var(--border)', background: !hasMore ? 'transparent' : 'var(--hover)', color: !hasMore ? 'var(--dim)' : 'var(--text)', cursor: !hasMore ? 'not-allowed' : 'pointer' } }, 'Next →')
      )
    )
  );
}

/* ── Time-slider left bound ──────────────────────────────────────────────────
 * The slider should reach back to the oldest element being looked at. Order of
 * preference: the oldest createTime found in the view's own data (egeriaMinCreateTime),
 * else the oldest element Egeria holds (/api/catalog/oldest-create-time, fetched
 * once per page load), else the last 30 days. */
function egeriaMinCreateTime(items) {
  var best = null;
  function consider(t) { if (t && (best === null || new Date(t).getTime() < new Date(best).getTime())) best = t; }
  function walk(x, depth) {
    if (!x || typeof x !== 'object' || depth > 6) return;
    if (Array.isArray(x)) { x.forEach(function(y) { walk(y, depth + 1); }); return; }
    var v = x.versions || (x.elementHeader && x.elementHeader.versions) || (x.header && x.header.versions) || {};
    var t = x.createTime || v.createTime;
    if (typeof t === 'string' && !isNaN(new Date(t).getTime())) consider(t);
    if (x.children) walk(x.children, depth + 1);
  }
  walk(items, 0);
  return best;
}

var _oldestCreate = { value: null, promise: null };
function useEgeriaOldestCreateTime() {
  var _s = React.useState(_oldestCreate.value), v = _s[0], setV = _s[1];
  React.useEffect(function() {
    if (_oldestCreate.value) { setV(_oldestCreate.value); return; }
    if (!_oldestCreate.promise) {
      _oldestCreate.promise = egeriaFetch('/api/catalog/oldest-create-time', null)
        .then(function(r) { return r.ok ? r.json() : null; })
        .then(function(j) { _oldestCreate.value = (j && j.createTime) || null; return _oldestCreate.value; })
        .catch(function() { return null; })
        .then(function(t) { if (!t) _oldestCreate.promise = null; return t; });  // don't cache a failure
    }
    var alive = true;
    _oldestCreate.promise.then(function(t) { if (alive && t) setV(t); });
    return function() { alive = false; };
  }, []);
  return v;
}

/* ───────────────────────────────────────────────────────────────────────────
 * Time slider — emits an as_of_time ISO string (or null = "now") for
 * point-in-time / historical queries. Generalised from the Lineage Explorer
 * (LE-3) with inline styles so it carries no CSS-class dependency. Props:
 *   createTime — ISO string forcing the slider's left bound
 *   items      — the data in view; left bound = oldest createTime found in it
 *                (see egeriaMinCreateTime). With neither, the left bound is the
 *                oldest element in Egeria, else 30 days ago.
 *   onChange(asOfTimeOrNull) — fired on release; null means "now"
 *   label — optional heading (default "Time Slider")
 * ─────────────────────────────────────────────────────────────────────────── */
function TimeSlider({ createTime, items, onChange, label }) {
  var nowMs   = Date.now();
  var oldestEverything = useEgeriaOldestCreateTime();
  var inView  = createTime || egeriaMinCreateTime(items);
  var boundIso = inView || oldestEverything;
  var startMs = boundIso ? new Date(boundIso).getTime() : (nowMs - 30 * 24 * 3600 * 1000);
  if (isNaN(startMs) || startMs >= nowMs) startMs = nowMs - 30 * 24 * 3600 * 1000;

  var _val = React.useState(nowMs), val = _val[0], setVal = _val[1];
  React.useEffect(function() { setVal(nowMs); }, [createTime]);

  function fmt(ms) {
    return new Date(ms).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' });
  }
  function onCommit(ms) {
    var ms2 = parseInt(ms, 10);
    setVal(ms2);
    var isNow = ms2 >= nowMs - 60000; // within 1 min of now = "now"
    onChange(isNow ? null : new Date(ms2).toISOString());
  }

  return React.createElement('div', { style: { background: 'var(--card)', border: '1px solid var(--border)', borderRadius: 8, padding: '14px 18px', marginBottom: 18 } },
    React.createElement('div', { style: { fontSize: 11, fontWeight: 700, letterSpacing: '0.06em', textTransform: 'uppercase', color: 'var(--muted)', marginBottom: 10 } }, label || 'Time Slider'),
    React.createElement('div', { style: { display: 'flex', alignItems: 'center', gap: 10 } },
      React.createElement('input', {
        type: 'range',
        style: { flex: 1, accentColor: 'var(--accent)', cursor: 'pointer' },
        min: String(startMs), max: String(nowMs), value: String(val),
        onChange:   function(e) { setVal(parseInt(e.target.value, 10)); },
        onMouseUp:  function(e) { onCommit(e.target.value); },
        onTouchEnd: function(e) { onCommit(e.target.value); },
        onKeyUp:    function(e) { onCommit(e.target.value); },
      }),
      React.createElement('span', { style: { fontSize: 11, color: 'var(--accent)', whiteSpace: 'nowrap', minWidth: 110, textAlign: 'right' } },
        val >= nowMs - 60000 ? 'Now' : fmt(val))
    ),
    React.createElement('div', { style: { display: 'flex', justifyContent: 'space-between', fontSize: 10, color: 'var(--dim)', marginTop: 4 } },
      React.createElement('span', null, fmt(startMs)),
      React.createElement('span', null, 'Now')
    )
  );
}

/* ───────────────────────────────────────────────────────────────────────────
 * Cross-app navigation resolver (shared). Single source of truth for "which
 * Egeria Explorer panel displays element type X". Used for OUTGOING cross-links
 * from any module (Audit, Catalog, …). resolveExplorerNav walks superTypeNames
 * when there's no exact typeName match; crossAppNavigate opens the deep-link in a
 * new tab (the target views read ?guid/?kind on cold load).
 * ─────────────────────────────────────────────────────────────────────────── */
// Cross-app routing table lives in static/type-nav-map.json now (loaded by
// static/type-nav-resolve.js, which this file's HTML consumers all load
// alongside egeria-shared-ui.js — see design-docs/type-system-audit.md).
// resolveExplorerNav() is kept as a thin wrapper: it used to look up
// EGERIA_EXPLORER_NAV directly; now it delegates to the shared resolver and
// only forwards the hash/kind shape callers here expect.
function resolveExplorerNav(item) {
  if (!item) return null;
  var supers = item.superTypeNames || item.superTypes || [];
  var nav = (typeof resolveTypeNav === 'function') ? resolveTypeNav(item.typeName, supers) : null;
  if (!nav || !nav.explorerHash) return null;
  return { hash: nav.explorerHash, kind: nav.kind };
}

function _isCatalogType(item) {
  // Types displayed in the Tech Catalog (resolves ?guid via its element-nav).
  var st = item.superTypeNames || item.superTypes || [];
  var tn = item.typeName || '';
  if (st.indexOf('Asset') !== -1 || tn === 'Endpoint' || tn === 'SoftwareCapability' || st.indexOf('SoftwareCapability') !== -1) return true;
  // Falls back to the type-nav map for types Tech Catalog owns an internal
  // view for (catalogSection) but that aren't Assets/Endpoint/SoftwareCapability
  // — e.g. Namespace, a Collection subtype. Only when there's no explorerHash:
  // a type with both (GlossaryTerm, GovernanceActionProcess) already resolved
  // via resolveExplorerNav() above and never reaches this fallback.
  var nav = (typeof resolveTypeNav === 'function') ? resolveTypeNav(tn, st) : null;
  return !!(nav && nav.catalogSection && !nav.explorerHash);
}

/* Unified element-nav: prefer an Explorer panel, else the Tech Catalog. Returns
 * { app, hash?, kind? } or null.
 * Notification/Meeting/ToDo/Review (Action Center) and ValidMetadataValue used
 * to be special-cased here in code; they're now plain entries in
 * static/type-nav-map.json (explorerHash: 'action-center' / 'valid-values')
 * and fall out of the generic resolveExplorerNav() call below — no code path
 * needed for them any more.
 * EngineAction is the one type that still needs an explicit special case: it
 * doesn't route to an Egeria Explorer hash at all (unlike every map entry),
 * it opens the egeria-operations app directly — a genuinely different target
 * app, not just a different hash — deep-linked by ?guid= rather than by an
 * Explorer {hash}, so it isn't data-driven like the map entries. Must
 * be checked before the generic Asset-supertype fallback below, which would
 * otherwise route it to Tech Catalog's generic mixed "Actions" tab
 * (metadata_element_type="Action", no per-subtype detail). */
function resolveElementNav(item) {
  if (!item) return null;
  if ((item.typeName || '') === 'EngineAction') return { app: 'egeria-operations' };
  var ex = resolveExplorerNav(item);
  if (ex) return { app: 'egeria-explorer', hash: ex.hash, kind: ex.kind };
  if (_isCatalogType(item)) return { app: 'tech-catalog' };
  return null;
}

function isElementLinkable(item) { return !!resolveElementNav(item); }

/* Open the Egeria Audit tab for an element (INCOMING cross-link target). */
function auditNavigate(guid, tab) {
  if (!guid) return false;
  window.open('/egeria-audit?guid=' + encodeURIComponent(guid) + (tab ? '&tab=' + encodeURIComponent(tab) : '') + '#' + (tab || 'exceptions'), '_blank');
  return true;
}

function crossAppNavigate(item, explicitNav) {
  var nav = explicitNav || resolveElementNav(item);
  if (!nav || !item || !item.guid) return false;
  if (nav.app === 'tech-catalog') {
    window.open('/tech-catalog?guid=' + encodeURIComponent(item.guid), '_blank');
    return true;
  }
  if (nav.app === 'egeria-operations') {
    // Engine Actions tab, with ?guid= preselecting the action (ActionsTab in
    // egeria-operations.html reads it).
    window.open('/egeria-operations?tab=actions&guid=' + encodeURIComponent(item.guid) + '#actions', '_blank');
    return true;
  }
  var url = '/egeria-explorer?guid=' + encodeURIComponent(item.guid)
          + (nav.kind ? '&kind=' + encodeURIComponent(nav.kind) : '')
          + '#' + nav.hash;
  window.open(url, '_blank');
  return true;
}

/* ── Collapsible — a foldable titled section. ─────────────────────────────── */
// FoldTriangle — the one canonical fold/expand indicator, standardized across
// every collapsible/expandable affordance in the app: section headers
// (Collapsible, SubPane, Annotations) AND hierarchical tree drill-downs. A
// single glyph rotated via CSS transform/transition gives a real "turning"
// animation instead of an instant character swap. onClick/size/style are
// optional escape hatches for call sites that need the arrow itself
// clickable (independent of a row-level onClick) or a smaller footprint in
// deeply-nested trees; defaults match the section-header look.
function FoldTriangle({ open, onClick, size, style }) {
  return React.createElement('span', {
    onClick: onClick,
    style: Object.assign({
      display: 'inline-block', fontSize: size || 16, lineHeight: 1, flexShrink: 0,
      color: 'var(--accent)', transition: 'transform 0.15s ease',
      transform: open ? 'rotate(90deg)' : 'rotate(0deg)',
    }, style || {})
  }, '▶');
}

function Collapsible({ title, defaultOpen, count, children }) {
  var _o = React.useState(defaultOpen !== false), open = _o[0], setOpen = _o[1];
  return React.createElement('div', { style: { borderTop: '1px solid var(--border)' } },
    React.createElement('div', {
      onClick: function() { setOpen(!open); },
      style: { display: 'flex', alignItems: 'center', gap: 8, padding: '8px 4px', cursor: 'pointer', userSelect: 'none', fontSize: 11, fontWeight: 700, letterSpacing: '0.05em', textTransform: 'uppercase', color: 'var(--accent)' }
    },
      React.createElement(FoldTriangle, { open: open }),
      title,
      (count != null) && React.createElement('span', { style: { color: 'var(--dim)', fontWeight: 600 } }, '(' + count + ')')
    ),
    open && React.createElement('div', { style: { padding: '2px 4px 12px 18px' } }, children)
  );
}

// RawJsonViewer — "Copy raw JSON" debug affordance for advanced users: fetches
// the untransformed Egeria/pyegeria payload for a guid (via the generic
// /api/debug/raw/{guid} endpoint — tech_catalog_handler.py, but reachable from
// any app since all handlers share one FastAPI instance) instead of this
// app's serialized/flattened shape, and copies it straight to the clipboard —
// no inline display, just a copy action with a brief confirmation.
function RawJsonViewer({ guid, creds, depth }) {
  var _s = React.useState('idle'), state = _s[0], setState = _s[1]; // idle | loading | copied | error
  var asOf = useAsOf();                                              // the view's As-of slider (null = now)

  function handleClick() {
    if (state === 'loading') return;
    setState('loading');
    var url = '/api/debug/raw/' + encodeURIComponent(guid) + (depth != null ? '?depth=' + depth : '')
      + asOfParam(asOf, depth != null ? '&' : '?');
    egeriaFetch(url, creds).then(function(r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    }).then(function(d) {
      var payload = { fetch_method: d.fetch_method, raw: d.raw };
      return navigator.clipboard.writeText(JSON.stringify(payload, null, 2));
    }).then(function() {
      setState('copied');
      setTimeout(function() { setState('idle'); }, 1500);
    }).catch(function() {
      setState('error');
      setTimeout(function() { setState('idle'); }, 2000);
    });
  }

  var label = state === 'loading' ? 'Copying…'
    : state === 'copied' ? '✓ Copied raw JSON'
    : state === 'error' ? 'Copy failed'
    : 'Copy raw JSON (debug)' + (asOf ? ' as of ' + asOfLabel(asOf) : '');

  return React.createElement('div', {
    onClick: handleClick,
    style: { borderTop: '1px solid var(--border)', marginTop: 16, padding: '8px 4px', cursor: 'pointer',
             userSelect: 'none', fontSize: 11, fontWeight: 700, letterSpacing: '0.05em', textTransform: 'uppercase',
             color: state === 'copied' ? '#4ade80' : state === 'error' ? '#f87171' : 'var(--dim)',
             display: 'flex', alignItems: 'center', gap: 6 }
  }, '📋', label);
}

// Classifications that are internal infrastructure — never shown in the UI.
// Mirrors common_serialize.py's _SKIP_CLASSIFICATIONS.
var _SKIP_CLASSIFICATIONS = { Anchors: 1, LatestChange: 1, Memento: 1, TemplateSubstitute: 1, SpineObject: 1, SpineAttribute: 1, ObjectIdentifier: 1 };

// _classificationsFromHeader — JS port of common_serialize.py's _classifications():
// each classification is a named key directly on elementHeader (not a
// "classifications" list), with class === "ElementClassification". Converts
// to the [{typeName, properties}] shape ClassificationsAndRawJson expects, for
// call sites (e.g. ElementPropertiesPane) that only have a raw elementHeader.
function _classificationsFromHeader(hdr) {
  if (!hdr || typeof hdr !== 'object') return [];
  var result = [];
  Object.keys(hdr).forEach(function(key) {
    var val = hdr[key];
    if (!val || typeof val !== 'object') return;
    if (val.class !== 'ElementClassification') return;
    var clsName = val.classificationName || (val.type && val.type.typeName) || (key.charAt(0).toUpperCase() + key.slice(1));
    if (!clsName || _SKIP_CLASSIFICATIONS[clsName]) return;
    var flat = {};
    var rawProps = val.classificationProperties || {};
    Object.keys(rawProps).forEach(function(k) {
      if (k === 'class' || k === 'typeName') return;
      var v = rawProps[k];
      if (Array.isArray(v)) flat[k] = v.join(', ');
      else if (v !== null && typeof v !== 'object') flat[k] = String(v);
      else if (_isFlatMap(v)) flat[k] = v;
    });
    result.push({ typeName: clsName, properties: flat });
  });
  return result;
}

// Map-valued classification properties -- e.g. MemberPopularityProfile's
// explicitGetCountProfile, which maps each member GUID to that member's count --
// arrive as plain {key: value} objects (common_serialize.py's
// _map_property_value keeps them; it used to drop them). A key that is a GUID is
// shown as the element's display name, looked up once per GUID through
// /api/valid-values/resolve-name; until then, or if the lookup fails, the GUID.
var _GUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
var _guidNames = {};  // guid -> display name, or a Promise while it is being looked up

function _isFlatMap(v) {
  if (!v || typeof v !== 'object' || Array.isArray(v) || v.class) return false;
  var keys = Object.keys(v);
  return keys.length > 0 && keys.every(function(k) { return v[k] === null || typeof v[k] !== 'object'; });
}

function _resolveGuidName(guid, creds) {
  if (typeof _guidNames[guid] === 'string') return Promise.resolve(_guidNames[guid]);
  if (!_guidNames[guid]) {
    _guidNames[guid] = egeriaFetch('/api/valid-values/resolve-name/' + encodeURIComponent(guid), creds)
      .then(function(r) { return r.ok ? r.json() : null; })
      .then(function(d) { _guidNames[guid] = (d && d.displayName) || guid; return _guidNames[guid]; })
      .catch(function() { _guidNames[guid] = guid; return guid; });
  }
  return _guidNames[guid];
}

function ClassificationPropertyValue({ value, creds }) {
  var ctxCreds = React.useContext(CredContext);
  var effectiveCreds = creds || ctxCreds;
  var isMap = _isFlatMap(value);
  var guids = isMap ? Object.keys(value).filter(function(k) { return _GUID_RE.test(k); }) : [];
  var _t = React.useState(0), setTick = _t[1];
  React.useEffect(function() {
    var live = true;
    guids.forEach(function(g) {
      if (typeof _guidNames[g] !== 'string') {
        _resolveGuidName(g, effectiveCreds).then(function() { if (live) setTick(function(n) { return n + 1; }); });
      }
    });
    return function() { live = false; };
  }, [guids.join(',')]);
  if (!isMap) return String(value);
  return React.createElement('div', { style: { display: 'grid', gridTemplateColumns: 'auto auto', justifyContent: 'start', columnGap: 10, marginTop: 2 } },
    Object.keys(value).map(function(k) {
      var label = typeof _guidNames[k] === 'string' ? _guidNames[k] : k;
      return React.createElement(React.Fragment, { key: k },
        React.createElement('span', { title: k, style: { color: 'var(--text)', overflowWrap: 'anywhere' } }, label),
        React.createElement('span', { style: { color: 'var(--text)', textAlign: 'right', fontVariantNumeric: 'tabular-nums' } }, String(value[k])));
    }));
}

// ClassificationsAndRawJson — one shared insertion point for any Detail
// component: the foldable "Classifications" section (only rendered when the
// element actually carries any — closed by default, unlike Relationships,
// since classification data is usually secondary/governance-oriented rather
// than what a reader wants to see first) plus the "Copy raw JSON" debug
// affordance. Mirrors RelationshipSection's role for relationships — pass
// whatever object carries `guid` + `classifications` (the shape every
// _authored_fields(el)-based serializer now produces, common_serialize.py).
function ClassificationsAndRawJson({ item, creds }) {
  var ctxCreds = React.useContext(CredContext);
  var effectiveCreds = creds || ctxCreds;
  // Hook before the early return (rules of hooks). Grouped by classification
  // purpose once the map is ready; flat until then, or if the lookup failed.
  var cp = useClassificationPurposes(effectiveCreds);
  if (!item) return null;
  var classifs = item.classifications || [];
  function card(c) {
    return React.createElement('div', { key: c.typeName, style: { borderLeft: '3px solid var(--classif)', paddingLeft: 8, marginBottom: 6 } },
      React.createElement('div', { style: { fontSize: 12, fontWeight: 600, color: 'var(--classif)', marginBottom: Object.keys(c.properties || {}).length ? 4 : 0 } }, c.typeName),
      Object.entries(c.properties || {}).map(function(e) {
        return React.createElement('div', { key: e[0], style: { fontSize: 11, color: 'var(--muted)' } },
          e[0] + ': ', React.createElement('span', { style: { color: 'var(--text)' } }, React.createElement(ClassificationPropertyValue, { value: e[1], creds: effectiveCreds })));
      })
    );
  }
  var grouped = cp.ready && cp.serverReportsPurpose === true;
  return React.createElement(React.Fragment, null,
    classifs.length > 0 && React.createElement(Collapsible, { title: 'Classifications', count: classifs.length, defaultOpen: false },
      cp.serverReportsPurpose === false && React.createElement('div', {
        style: { fontSize: 11, color: 'var(--dim)', fontStyle: 'italic', padding: '0 0 6px' }
      }, CLS_PURPOSE_NONE_HINT),
      grouped
        ? groupByClassificationPurpose(classifs, function(c) { return c.typeName; }, cp.purposeOf, cp.unrecognisedOf).map(function(g) {
            return React.createElement(ClsPurposeGroup, { key: g.key, groupKey: g.key, count: g.items.length }, g.items.map(card));
          })
        : classifs.map(card)
    ),
    item.guid && React.createElement(RawJsonViewer, { guid: item.guid, creds: effectiveCreds })
  );
}

/* ── ElementPropertiesPane — render any Egeria element's header + properties
 * generically (used by the Audit detail panes; reusable elsewhere). `element`
 * is a get_element_by_guid JSON dict. Shows a cross-link button when the element
 * type is displayable in the Explorer. onCrossLink(item) overrides the default
 * crossAppNavigate (e.g. to add an audit deep-link). ─────────────────────── */
function ElementPropertiesPane({ element, onCrossLink }) {
  if (!element || typeof element !== 'object') {
    return React.createElement('div', { style: { fontSize: 12, color: 'var(--dim)', padding: '6px 0' } }, 'No details available.');
  }
  var hdr  = element.elementHeader || element;
  var type = (hdr.type || {});
  var vers = (hdr.versions || {});
  var props = element.properties || {};
  var item = { guid: hdr.guid || element.guid, typeName: type.typeName, superTypeNames: type.superTypeNames || [], classifications: _classificationsFromHeader(hdr) };

  var rows = [];
  function push(k, v) { if (v != null && String(v).trim() !== '') rows.push([k, String(v)]); }
  push('GUID', item.guid);
  push('Type', item.typeName);
  push('Created by', vers.createdBy);
  push('Create time', vers.createTime);
  push('Updated by', vers.updatedBy);
  push('Update time', vers.updateTime);
  Object.keys(props).sort().forEach(function(k) {
    if (k === 'class') return;
    var v = props[k];
    if (v != null && typeof v !== 'object') push(k, v);
  });

  var th = { padding: '4px 12px 4px 0', color: 'var(--dim)', verticalAlign: 'top', whiteSpace: 'nowrap', width: 150, fontSize: 12 };
  var td = { padding: '4px 0', color: 'var(--text)', wordBreak: 'break-word', fontSize: 12 };
  var _nav = resolveElementNav(item);
  var _label = _nav && _nav.app === 'tech-catalog' ? 'Open in The Catalog ↗' : 'Open in Egeria Explorer ↗';
  return React.createElement('div', null,
    _nav && React.createElement('button', {
      onClick: function() { if (onCrossLink) onCrossLink(item); else crossAppNavigate(item); },
      style: { fontSize: 11, padding: '2px 8px', borderRadius: 4, border: '1px solid rgba(96,165,250,.4)', background: 'rgba(96,165,250,.08)', color: 'var(--accent)', cursor: 'pointer', marginBottom: 8 }
    }, _label),
    React.createElement('table', { style: { width: '100%', borderCollapse: 'collapse' } },
      React.createElement('tbody', null,
        rows.map(function(r, i) {
          return React.createElement('tr', { key: i },
            React.createElement('td', { style: th }, r[0]),
            React.createElement('td', { style: td }, r[1]));
        })
      )
    ),
    React.createElement(ClassificationsAndRawJson, { item: item })
  );
}

/* ───────────────────────────────────────────────────────────────────────────
 * AuditRelationshipTab — the shared, reusable pane behind the Egeria Audit
 * Exceptions / Certifications / Licenses tabs. Driven by config so the three
 * tabs are one component:
 *   relType    : 'Exception' | 'Certification' | 'License'
 *   columns    : [[label, row => value], …] table columns
 *   actorRoles : ['steward'] | ['certifiedBy','custodian','recipient'] | …
 *   creds      : passed to egeriaFetch
 * Table is sortable + filterable; selecting a row lazy-loads a 3-section foldable
 * detail (end1 element, relationship props + resolved actors, end2 type) using
 * the shared ElementPropertiesPane / Collapsible / crossAppNavigate. Honours a
 * point-in-time TimeSlider (asOfTime threaded into every fetch).
 * ─────────────────────────────────────────────────────────────────────────── */
function _titleCase(s) { return (s || '').replace(/([A-Z])/g, ' $1').replace(/^./, function(c){ return c.toUpperCase(); }).trim(); }

function AuditRelationshipTab({ relType, columns, actorRoles, creds, focusGuid, onClearFocus }) {
  var _rows  = React.useState([]),        rows  = _rows[0],  setRows  = _rows[1];
  var _state = React.useState('loading'), state = _state[0], setState = _state[1];
  var _emsg  = React.useState(''),        errMsg= _emsg[0],  setErrMsg= _emsg[1];
  var _asOf  = React.useState(null),      asOf  = _asOf[0],  setAsOf  = _asOf[1];
  var _filter= React.useState(''),        filter= _filter[0],setFilter= _filter[1];
  var _sort  = React.useState(null),      sort  = _sort[0],  setSort  = _sort[1]; // {col, dir}
  var _sel   = React.useState(null),      sel   = _sel[0],   setSel   = _sel[1];  // selected row
  var _attempt = React.useState(0),       attempt = _attempt[0], setAttempt = _attempt[1];
  var rz = useColumnResize(columns.length, 160);
  var tableRef = React.useRef(null);
  var _th = React.useState(null), tableH = _th[0], setTableH = _th[1];  // detail-split height (px)
  function onSplitDown(e) {
    e.preventDefault();
    var h0 = tableRef.current ? tableRef.current.offsetHeight : 300, y0 = e.clientY;
    function mv(ev){ setTableH(Math.max(80, h0 + (ev.clientY - y0))); }
    function up(){ document.removeEventListener('mousemove', mv); document.removeEventListener('mouseup', up); }
    document.addEventListener('mousemove', mv); document.addEventListener('mouseup', up);
  }

  React.useEffect(function() {
    setState('loading'); setSel(null); setErrMsg('');
    var u = '/api/audit/relationships?type=' + encodeURIComponent(relType) + (asOf ? '&as_of_time=' + encodeURIComponent(asOf) : '');
    egeriaFetch(u, creds)
      .then(function(r) {
        if (r.ok) return r.json();
        var status = r.status;
        return r.json().catch(function(){ return {}; }).then(function(e) {
          var msg = e.detail || '';
          if (status === 401) throw new Error('Your session has expired or credentials are invalid (HTTP 401). Please reconnect.' + (msg ? ' — ' + msg : ''));
          if (status === 403) throw new Error('Your Egeria account does not have permission to view ' + relType.toLowerCase() + ' relationships (HTTP 403).' + (msg ? ' — ' + msg : ''));
          throw new Error('Failed to load (HTTP ' + status + ').' + (msg ? ' ' + msg : ''));
        });
      })
      .then(function(d){ setRows(d.items || []); setState('ready'); })
      .catch(function(e){ setErrMsg(e.message || 'Failed to load.'); setState('error'); });
  }, [relType, asOf, attempt]);

  // incoming cross-link: restrict to relationships touching a focus element
  var vis = rows;
  if (focusGuid) vis = vis.filter(function(r){ return (r.end1 && r.end1.guid === focusGuid) || (r.end2 && r.end2.guid === focusGuid); });
  if (filter.trim()) {
    var q = filter.trim().toLowerCase();
    vis = vis.filter(function(row) {
      return columns.some(function(c){ var v = c[1](row); return v != null && String(v).toLowerCase().indexOf(q) !== -1; });
    });
  }
  if (sort) {
    var gi = columns[sort.col][1], dir = sort.dir;
    vis = vis.slice().sort(function(a, b) {
      var va = gi(a), vb = gi(b); va = va == null ? '' : String(va); vb = vb == null ? '' : String(vb);
      var n = (!isNaN(va) && !isNaN(vb) && va !== '' && vb !== '') ? (Number(va) - Number(vb)) : va.localeCompare(vb);
      return dir === 'asc' ? n : -n;
    });
  }
  function toggleSort(i) {
    setSort(function(p){ if (!p || p.col !== i) return { col: i, dir: 'asc' }; if (p.dir === 'asc') return { col: i, dir: 'desc' }; return null; });
  }

  var th = { textAlign: 'left', padding: '6px 12px', borderBottom: '2px solid var(--border)', color: 'var(--accent)', fontSize: 11, whiteSpace: 'nowrap', position: 'sticky', top: 0, background: 'var(--panel)', cursor: 'pointer', userSelect: 'none', overflow: 'hidden' };
  var td = { padding: '5px 12px', borderBottom: '1px solid var(--border)', fontSize: 12, verticalAlign: 'top', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' };

  var focusBanner = focusGuid && React.createElement('div', { style: { padding: '6px 12px', display: 'flex', alignItems: 'center', gap: 8, fontSize: 12, background: 'rgba(96,165,250,.1)', borderBottom: '1px solid var(--border)', color: 'var(--accent)' } },
    '\uD83D\uDD0E Showing ' + relType.toLowerCase() + 's for the selected element',
    React.createElement('button', { onClick: function(){ if (onClearFocus) onClearFocus(); }, style: { marginLeft: 'auto', fontSize: 11, padding: '2px 8px', borderRadius: 4, border: '1px solid var(--border)', background: 'transparent', color: 'var(--muted)', cursor: 'pointer' } }, 'Clear'));

  var table = React.createElement('div', { ref: tableRef, style: { overflow: 'auto', flex: sel ? (tableH ? '0 0 ' + tableH + 'px' : '0 0 42%') : 1 } },
    React.createElement('table', { style: { borderCollapse: 'collapse', tableLayout: 'fixed', width: rz.tableWidth ? rz.tableWidth + 'px' : '100%', minWidth: '100%' } },
      React.createElement('colgroup', null, columns.map(function(c, i){
        return React.createElement('col', { key: i, style: { width: ((rz.widths && rz.widths[i]) || rz.defaultW) + 'px' } });
      })),
      React.createElement('thead', null, React.createElement('tr', null,
        columns.map(function(c, i){
          var arrow = sort && sort.col === i ? (sort.dir === 'asc' ? ' ↑' : ' ↓') : ' ↕';
          return React.createElement('th', { key: i, style: th, onClick: function(){ toggleSort(i); } }, c[0] + arrow, colResizeHandle(rz.onResizeDown, i));
        })
      )),
      React.createElement('tbody', null, vis.map(function(row, ri){
        var on = sel && sel.relationshipGuid === row.relationshipGuid;
        return React.createElement('tr', { key: row.relationshipGuid || ri,
          onClick: function(){ setSel(on ? null : row); },
          style: { cursor: 'pointer', background: on ? 'rgba(96,165,250,.12)' : (ri % 2 ? 'rgba(255,255,255,0.02)' : 'transparent') } },
          columns.map(function(c, ci){ var v = c[1](row); v = (v == null || v === '') ? '' : String(v);
            return React.createElement('td', { key: ci, style: td, title: v }, v); }));
      }))
    )
  );

  return React.createElement('div', { style: { display: 'flex', flexDirection: 'column', height: '100%', overflow: 'hidden' } },
    React.createElement('div', { style: { padding: '8px 10px', display: 'flex', gap: 10, alignItems: 'flex-start' } },
      React.createElement('div', { style: { flex: '0 0 320px' } }, React.createElement(TimeSlider, { onChange: setAsOf, label: 'As of' })),
      React.createElement('input', { type: 'search', placeholder: 'Filter ' + relType.toLowerCase() + 's…', value: filter,
        onChange: function(e){ setFilter(e.target.value); },
        style: { flex: 1, alignSelf: 'center', fontSize: 12, padding: '5px 9px', borderRadius: 4, border: '1px solid var(--border)', background: 'var(--bg)', color: 'inherit', outline: 'none' } }),
      React.createElement('button', { className: 'btn-sm', style: { alignSelf: 'center' }, onClick: function(){ setAttempt(function(a){ return a + 1; }); } }, '↻ Refresh'),
      React.createElement('span', { title: 'Results are filtered by your governance-zone access rights — elements in zones you cannot access are hidden, so two users may see different counts.',
        style: { alignSelf: 'center', fontSize: 11, color: 'var(--dim)', cursor: 'help', whiteSpace: 'nowrap', border: '1px solid var(--border)', borderRadius: 12, padding: '2px 9px' } }, '🔒 filtered by your access')
    ),
    state === 'loading' ? React.createElement('div', { style: { padding: 24, color: 'var(--muted)', fontSize: 13 } }, 'Loading ' + relType + ' relationships…')
    : state === 'error' ? React.createElement('div', { style: { padding: 24, color: '#f87171', fontSize: 13, lineHeight: 1.6 } }, errMsg || 'Failed to load.')
    : rows.length === 0 ? React.createElement('div', { style: { padding: 24, color: 'var(--muted)', fontSize: 13, lineHeight: 1.6 } },
        React.createElement('div', null, 'No ' + relType.toLowerCase() + 's are visible to you' + (asOf ? ' as of the selected time.' : '.')),
        React.createElement('div', { style: { fontSize: 12, color: 'var(--dim)', marginTop: 6 } }, '🔒 Results are filtered by your governance-zone access rights — there may be ' + relType.toLowerCase() + 's in zones your user cannot access.'))
    : React.createElement(React.Fragment, null,
        focusBanner,
        table,
        sel && React.createElement('div', { onMouseDown: onSplitDown, title: 'Drag to resize', style: { height: 6, flexShrink: 0, cursor: 'row-resize', background: 'var(--border)', borderTop: '1px solid var(--panel)', borderBottom: '1px solid var(--panel)' } }),
        sel && React.createElement('div', { style: { flex: 1, overflow: 'auto', padding: '6px 14px' } },
          React.createElement(AuditDetailPanel, { row: sel, relType: relType, actorRoles: actorRoles, creds: creds, asOf: asOf }))
      )
  );
}

/* The 3-section foldable detail for a selected audit relationship. */
function AuditDetailPanel({ row, relType, actorRoles, creds, asOf }) {
  var _e1 = React.useState({ st: 'idle', el: null }), e1 = _e1[0], setE1 = _e1[1];
  var _e2 = React.useState({ st: 'idle', el: null }), e2 = _e2[0], setE2 = _e2[1];
  var _ac = React.useState({}),                       actors = _ac[0], setActors = _ac[1]; // role -> {st, el}
  var q = asOf ? '&as_of_time=' + encodeURIComponent(asOf) : '';

  React.useEffect(function() {
    setE1({ st: 'loading', el: null }); setE2({ st: 'loading', el: null }); setActors({});
    function _authMsg(status) {
      if (status === 401) return 'Session expired or credentials invalid (HTTP 401).';
      if (status === 403) return 'Not authorized to view this element (HTTP 403).';
      return 'Could not load (HTTP ' + status + ').';
    }
    function load(guid, set) {
      if (!guid) { set({ st: 'none', el: null }); return; }
      egeriaFetch('/api/audit/element/' + encodeURIComponent(guid) + '?_=1' + q, creds)
        .then(function(r) {
          if (r.ok) return r.json().then(function(d){ set({ st: 'ready', el: d }); });
          set({ st: 'error', el: null, msg: _authMsg(r.status) });
        })
        .catch(function(){ set({ st: 'error', el: null, msg: 'Could not load.' }); });
    }
    load(row.end1 && row.end1.guid, setE1);
    load(row.end2 && row.end2.guid, setE2);
    (actorRoles || []).forEach(function(role) {
      var val = row.props[role]; if (!val) return;
      var pname = row.props[role + 'PropertyName']; var tname = row.props[role + 'TypeName'];
      setActors(function(p){ return Object.assign({}, p, { [role]: { st: 'loading', el: null } }); });
      var u = '/api/audit/actor?value=' + encodeURIComponent(val)
            + (pname ? '&property_name=' + encodeURIComponent(pname) : '')
            + (tname ? '&type_name=' + encodeURIComponent(tname) : '') + q;
      egeriaFetch(u, creds)
        .then(function(r) {
          if (r.ok) return r.json().then(function(d){ setActors(function(p){ return Object.assign({}, p, { [role]: { st: 'ready', el: d } }); }); });
          setActors(function(p){ return Object.assign({}, p, { [role]: { st: 'error', el: null, msg: _authMsg(r.status) } }); });
        })
        .catch(function(){ setActors(function(p){ return Object.assign({}, p, { [role]: { st: 'error', el: null, msg: 'Could not load.' } }); }); });
    });
  }, [row.relationshipGuid, asOf]);

  function paneFor(s) {
    if (!s || s.st === 'loading') return React.createElement('div', { style: { fontSize: 12, color: 'var(--dim)' } }, 'Loading…');
    if (s.st === 'error') return React.createElement('div', { style: { fontSize: 12, color: '#f87171' } }, s.msg || 'Could not load.');
    if (s.st === 'none') return React.createElement('div', { style: { fontSize: 12, color: 'var(--dim)' } }, 'Not specified.');
    return React.createElement(ElementPropertiesPane, { element: s.el });
  }

  var propRows = Object.keys(row.props || {}).filter(function(k){ return typeof row.props[k] !== 'object'; }).sort();
  var pth = { padding: '3px 12px 3px 0', color: 'var(--dim)', verticalAlign: 'top', whiteSpace: 'nowrap', width: 160, fontSize: 12 };
  var ptd = { padding: '3px 0', color: 'var(--text)', wordBreak: 'break-word', fontSize: 12 };

  return React.createElement('div', null,
    React.createElement(Collapsible, { title: (row.end1.typeName || 'Affected element'), defaultOpen: true }, paneFor(e1)),
    React.createElement(Collapsible, { title: relType + ' properties & actors', defaultOpen: true },
      React.createElement('table', { style: { width: '100%', borderCollapse: 'collapse', marginBottom: 8 } },
        React.createElement('tbody', null, propRows.map(function(k){
          return React.createElement('tr', { key: k },
            React.createElement('td', { style: pth }, _titleCase(k)),
            React.createElement('td', { style: ptd }, String(row.props[k])));
        }))
      ),
      (actorRoles || []).map(function(role){
        var st = actors[role]; if (!row.props[role]) return null;
        return React.createElement('div', { key: role, style: { marginTop: 6 } },
          React.createElement('div', { style: { fontSize: 11, fontWeight: 700, color: 'var(--muted)', marginBottom: 2 } }, _titleCase(role)),
          paneFor(st));
      })
    ),
    React.createElement(Collapsible, { title: (row.end2.typeName || relType + ' type'), defaultOpen: false }, paneFor(e2))
  );
}

/* ── useColumnResize — shared drag-to-resize for table columns. Returns
 * { widths, onResizeDown(e, i), tableWidth }. Pair with table-layout:fixed + a
 * <colgroup>, and put a colResizeHandle in each <th>. ─────────────────────── */
function useColumnResize(count, defaultW) {
  defaultW = defaultW || 150;
  var _w = React.useState(null), widths = _w[0], setWidths = _w[1];
  var dragRef = React.useRef(null);
  React.useEffect(function() {
    var a = []; for (var i = 0; i < count; i++) a.push(defaultW); setWidths(a);
  }, [count]);
  function onResizeDown(e, idx) {
    e.preventDefault(); e.stopPropagation();
    var startW = (widths && widths[idx]) || defaultW;
    dragRef.current = { idx: idx, startX: e.clientX, startW: startW };
    function mv(ev) {
      if (!dragRef.current) return;
      var dx = ev.clientX - dragRef.current.startX;
      var nw = Math.max(40, dragRef.current.startW + dx);
      setWidths(function(prev){ var n = (prev || []).slice(); n[dragRef.current.idx] = nw; return n; });
    }
    function up() { dragRef.current = null; document.removeEventListener('mousemove', mv); document.removeEventListener('mouseup', up); }
    document.addEventListener('mousemove', mv); document.addEventListener('mouseup', up);
  }
  var tableWidth = widths ? widths.reduce(function(s, w){ return s + w; }, 0) : null;
  return { widths: widths, onResizeDown: onResizeDown, tableWidth: tableWidth, defaultW: defaultW };
}

function colResizeHandle(onResizeDown, idx) {
  // width: 6 is the visible dotted border; the handle's actual mousedown hit
  // target is 12px (right: -3 either side of that line) — 6px was too easy to
  // miss and land on the neighbouring header's text-select/sort-click instead.
  // At 0.45 opacity the line itself was reported as effectively invisible at
  // rest (confirmed present in the DOM with correct geometry, just too faint
  // to notice) — bumped the resting opacity and added a mouseenter/mouseleave
  // brighten. This is a plain function (not a component — called per-column
  // inside a .map() loop, so it can't safely use hooks), hence the imperative
  // style mutation instead of React state for the hover effect.
  return React.createElement('div', {
    onMouseDown: function(e){ onResizeDown(e, idx); },
    onClick: function(e){ e.stopPropagation(); },
    onMouseEnter: function(e){ var line = e.currentTarget.firstChild; if (line) line.style.borderRightColor = 'rgba(96,165,250,0.9)'; },
    onMouseLeave: function(e){ var line = e.currentTarget.firstChild; if (line) line.style.borderRightColor = 'rgba(96,165,250,0.6)'; },
    style: { position: 'absolute', right: -3, top: 0, bottom: 0, width: 12, cursor: 'col-resize', zIndex: 2 }
  },
    React.createElement('div', { style: { position: 'absolute', right: 3, top: 0, bottom: 0, width: 6, borderRight: '2px dotted rgba(96,165,250,0.6)' } })
  );
}

/* ── makeResizableCols — hook-free column resize for plain render-helper
 * functions (e.g. TechTable) that get called directly inside another
 * component's render, often inside a .map() loop — a variable number of
 * calls per render, so they can't safely use useColumnResize's hooks
 * (React requires a fixed hook-call count/order per component). This writes
 * directly to each <col> element's DOM style on drag instead of going
 * through React state, so no hooks are needed at all — safe to call from
 * anywhere, any number of times, per render.
 *
 * Usage: var rz = makeResizableCols(headers.length, initialWidths);
 *   <table style="table-layout:fixed"> + resizableColgroup(rz.refs) +
 *   <th>{h}{colResizeHandle(rz.onResizeDown, i)}</th> (th needs position:relative). ── */
function makeResizableCols(count, initialWidths) {
  var refs = [];
  for (var i = 0; i < count; i++) refs.push(React.createRef());
  function onResizeDown(e, idx) {
    e.preventDefault(); e.stopPropagation();
    var colEl = refs[idx].current;
    var startX = e.clientX;
    var startW = colEl ? colEl.getBoundingClientRect().width : 120;
    function mv(ev) {
      var dx = ev.clientX - startX;
      var nw = Math.max(40, startW + dx);
      if (refs[idx].current) refs[idx].current.style.width = nw + 'px';
    }
    function up() { document.removeEventListener('mousemove', mv); document.removeEventListener('mouseup', up); }
    document.addEventListener('mousemove', mv); document.addEventListener('mouseup', up);
  }
  return { refs: refs, onResizeDown: onResizeDown, initialWidths: initialWidths || [] };
}

function resizableColgroup(rz) {
  return React.createElement('colgroup', null, rz.refs.map(function(ref, i) {
    var w = rz.initialWidths[i];
    return React.createElement('col', { key: i, ref: ref, style: w ? { width: w } : undefined });
  }));
}

/* ── GenericPropertiesTable — shared by Egeria Explorer + Tech Catalog ───────
 * Renders every scalar property of `item` as a label:value row, instead of
 * each Detail component hand-picking a fixed field list. This is what makes
 * a property like `authors` (AuthoredReferenceable) show up automatically,
 * everywhere, without a per-type frontend change — the backend just needs to
 * include it in the item it hands to this component (see common_serialize.py
 * ::_authored_fields, which every *_handler.py serializer now merges in).
 *
 * Props:
 *   item     — the object whose scalar keys become rows
 *   priority — key names to show first, in this order (e.g. ['description'])
 *   skip     — additional key names to exclude beyond _GENERIC_PROPS_SKIP
 *              (header/relationship/classification keys already shown
 *              elsewhere are skipped by default)
 *   extra    — [[label, value], ...] rows appended after the generic ones,
 *              for computed/derived values that aren't plain item keys
 */
var _GENERIC_PROPS_SKIP = new Set([
  'class', 'guid', 'typeName', 'superTypeNames', 'displayName', 'name',
  'classifications', 'relationships', 'hasSchema', 'hasLineage', 'hasAnnotations',
  'createTime', 'updateTime', 'createdBy', 'updatedBy', 'maintainedBy', 'version',
  'description', '_header',
]);
var _GENERIC_PROPS_LABELS = {
  qualifiedName: 'Qualified Name', authors: 'Authors', contentStatus: 'Content Status',
  userDefinedContentStatus: 'User-Defined Content Status', description: 'Description',
  guid: 'GUID',
};
function _titleCaseKey(key) {
  var s = String(key).replace(/([a-z0-9])([A-Z])/g, '$1 $2').replace(/_/g, ' ');
  return s.charAt(0).toUpperCase() + s.slice(1);
}
// A value is "scalar enough" for the generic table if it's a plain string/number/
// boolean, or an array of such (e.g. authors: ['alice','bob']). Plain objects and
// arrays-of-objects are curated relationship/nested-element data already rendered
// by a dedicated section elsewhere (e.g. blueprint.components, project.relationships)
// — showing them here would just stringify to "[object Object]".
function _isScalarForPropsTable(v) {
  if (Array.isArray(v)) return v.every(function(x) { return x === null || typeof x !== 'object'; });
  return typeof v !== 'object';
}
function _genericPropsRows(item, priority, skip) {
  if (!item) return [];
  var skipSet = new Set(_GENERIC_PROPS_SKIP);
  (skip || []).forEach(function(k) { skipSet.add(k); });
  var isEmpty = function(v) { return v === undefined || v === null || (typeof v === 'string' && !v.trim()) || (Array.isArray(v) && v.length === 0); };
  var rows = [], seen = new Set();
  (priority || []).forEach(function(k) {
    if (skipSet.has(k) || seen.has(k) || isEmpty(item[k])) return;
    rows.push([k, item[k]]); seen.add(k);
  });
  Object.keys(item).sort().forEach(function(k) {
    if (skipSet.has(k) || seen.has(k) || _isMermaidKey(k)) return;
    var v = item[k];
    if (isEmpty(v) || !_isScalarForPropsTable(v)) return;
    rows.push([k, v]); seen.add(k);
  });
  return rows;
}
function GenericPropertiesTable({ item, priority, skip, extra, renderValue }) {
  var rows = _genericPropsRows(item, priority, skip);
  (extra || []).forEach(function(r) {
    var v = r[1];
    if (v !== undefined && v !== null && String(v).trim() !== '') rows.push(r);
  });
  if (rows.length === 0) return null;
  var mono = new Set(['qualifiedName', 'guid']);
  var rz = makeResizableCols(2, ['160px', 'auto']);
  return React.createElement('table', { style: { width: '100%', borderCollapse: 'collapse', fontSize: 12, tableLayout: 'fixed' } },
    resizableColgroup(rz),
    React.createElement('tbody', null,
      rows.map(function(r, ri) {
        var key = r[0], val = r[1];
        var label = _GENERIC_PROPS_LABELS[key] || _titleCaseKey(key);
        var isMono = mono.has(key);
        // renderValue lets a caller customize specific rows (e.g. markdown for a
        // long-text field) without every consumer of this shared table needing
        // the same special-casing baked in.
        var raw = Array.isArray(val) ? val.join(', ') : String(val);
        var display = isMono || !renderValue ? raw : renderValue(key, raw);
        return React.createElement('tr', { key: key, style: { borderTop: '1px solid var(--border)' } },
          React.createElement('td', { style: { padding: '5px 12px 5px 0', color: 'var(--dim)', verticalAlign: 'top', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', position: ri === 0 ? 'relative' : 'static' } },
            label, ri === 0 && colResizeHandle(rz.onResizeDown, 0)),
          React.createElement('td', { style: { padding: '5px 0', color: 'var(--text)', wordBreak: 'break-all', fontFamily: isMono ? 'ui-monospace,monospace' : 'inherit', fontSize: isMono ? 11 : 12 } }, display)
        );
      })
    )
  );
}

// AdditionalPropertiesTable — renders a Referenceable's `additionalProperties`
// (a plain Map<String,String>, e.g. ValidMetadataValue's "explanation" note or
// spec-property placeholder documentation) as its own compact sub-table, rather
// than folded into GenericPropertiesTable as one long "k: v; k2: v2" cell.
// `data` is the raw {key: value} dict — pass item.additionalProperties straight
// through (backend keeps it structured for exactly this; see digital_products_
// handler.py's _serialize_node).
function AdditionalPropertiesTable({ data }) {
  var entries = Object.entries(data || {}).filter(function(e) { return e[1] !== undefined && e[1] !== null && String(e[1]).trim() !== ''; });
  if (entries.length === 0) return null;
  var rz = makeResizableCols(2, ['180px', 'auto']);
  return React.createElement('div', { style: { marginTop: 12 } },
    React.createElement('div', { style: { fontSize: 11, fontWeight: 700, letterSpacing: '0.05em', textTransform: 'uppercase', color: 'var(--dim)', marginBottom: 6 } },
      'Additional Properties (' + entries.length + ')'),
    React.createElement('table', { style: { width: '100%', borderCollapse: 'collapse', fontSize: 12, tableLayout: 'fixed', border: '1px solid var(--border)', borderRadius: 4 } },
      resizableColgroup(rz),
      React.createElement('tbody', null,
        entries.map(function(e, ri) {
          return React.createElement('tr', { key: e[0], style: { borderTop: ri === 0 ? 'none' : '1px solid var(--border)' } },
            React.createElement('td', { style: { padding: '5px 12px', color: 'var(--dim)', verticalAlign: 'top', wordBreak: 'break-word', background: 'var(--panel)', position: ri === 0 ? 'relative' : 'static' } },
              e[0], ri === 0 && colResizeHandle(rz.onResizeDown, 0)),
            React.createElement('td', { style: { padding: '5px 12px', color: 'var(--text)', wordBreak: 'break-word' } }, String(e[1]))
          );
        })
      )
    )
  );
}

/* ── HeaderInfoButton — pops up elementHeader metadata (guid, type, status,
 * version, created/updated by+time) common to every element, regardless of
 * type. Mirrors the "Show Context Diagram" toggle-button convention used for
 * mermaid graphs. Drop into any Detail component's header-button row next to
 * CopyJsonButton. `header` is the normalized subset a backend serializer
 * produces via common_serialize.py::_header_summary (or an equivalent
 * frontend-side pick of guid/typeName/status/version/createdBy/etc off the
 * item, for handlers not yet updated to send a dedicated `_header` field). ── */
function _fmtHeaderDate(iso) {
  if (!iso) return '';
  try { return new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }); } catch (e) { return iso; }
}
function HeaderInfoButton({ header }) {
  var _open = React.useState(false), open = _open[0], setOpen = _open[1];
  if (!header) return null;
  var rows = [
    ['GUID', header.guid],
    ['Type', header.typeName],
    ['Status', header.status],
    ['Version', header.version],
    ['Created By', header.createdBy],
    ['Create Time', _fmtHeaderDate(header.createTime)],
    ['Updated By', header.updatedBy],
    ['Update Time', _fmtHeaderDate(header.updateTime)],
    ['Maintained By', Array.isArray(header.maintainedBy) ? header.maintainedBy.join(', ') : header.maintainedBy],
  ].filter(function(r) { return r[1] !== undefined && r[1] !== null && String(r[1]).trim() !== ''; });
  if (rows.length === 0) return null;
  return React.createElement('div', { style: { position: 'relative', display: 'inline-block' } },
    React.createElement('button', {
      onClick: function(e) { e.stopPropagation(); setOpen(function(o) { return !o; }); },
      title: 'Show element header (guid, status, version, created/updated metadata)',
      style: { fontSize: 11, padding: '3px 9px', borderRadius: 4, border: '1px solid var(--border)',
               background: open ? 'rgba(96,165,250,.1)' : 'transparent', color: open ? 'var(--accent)' : 'var(--dim)',
               cursor: 'pointer', whiteSpace: 'nowrap' }
    }, 'ℹ Header'),
    open && React.createElement(React.Fragment, null,
      React.createElement('div', { onClick: function() { setOpen(false); }, style: { position: 'fixed', inset: 0, zIndex: 19 } }),
      React.createElement('div', {
        onClick: function(e) { e.stopPropagation(); },
        style: { position: 'absolute', top: '100%', right: 0, marginTop: 4, zIndex: 20, background: 'var(--card)',
                 border: '1px solid var(--border)', borderRadius: 6, padding: '10px 12px', minWidth: 260,
                 boxShadow: '0 4px 16px rgba(0,0,0,.35)' }
      },
        rows.map(function(r) {
          return React.createElement('div', { key: r[0], style: { display: 'flex', gap: 8, fontSize: 11, padding: '2px 0' } },
            React.createElement('span', { style: { color: 'var(--dim)', minWidth: 100, flexShrink: 0 } }, r[0]),
            React.createElement('span', { style: { color: 'var(--text)', wordBreak: 'break-all' } }, String(r[1]))
          );
        })
      )
    )
  );
}

/* ── Shared sort / filter / pill utilities ───────────────────────────────── */
function applySort(rows, sort, keys) {
  var key = sort.col != null ? keys[sort.col] : null;
  if (!key) return rows;
  return rows.slice().sort(function(a, b) {
    var av = (a[key] == null ? '' : String(a[key])).toLowerCase();
    var bv = (b[key] == null ? '' : String(b[key])).toLowerCase();
    var r = av < bv ? -1 : av > bv ? 1 : 0;
    return sort.dir === 'asc' ? r : -r;
  });
}

function thSortable(sort, setSort, i, h, rzDown, thStyle) {
  var el = React.createElement;
  var isSorted = sort.col === i;
  var indicator = isSorted
    ? el('span', { style:{ fontSize:9, opacity:0.8 } }, sort.dir === 'asc' ? ' ↑' : ' ↓')
    : el('span', { style:{ fontSize:9, opacity:0.2 } }, ' ⇅');
  return el('th', { key:i, style: Object.assign({}, thStyle, { cursor:'pointer', userSelect:'none' }),
    onClick: function(){ setSort(function(s){ return { col:i, dir: s.col===i ? (s.dir==='asc'?'desc':'asc') : 'asc' }; }); } },
    h, indicator, rzDown ? colResizeHandle(rzDown, i) : null);
}

/* simplePillRow: filter pills without colour-coded status maps.
   values    : array of string keys
   labelFn   : key → display string
   fSet      : current Set<string>
   setFSet   : state setter */
// ── CopyJsonButton ────────────────────────────────────────────────────────────
// Small utility button for advanced users: copies the raw JSON payload for any
// property view to the clipboard. Pass the object/array directly as `data`.
function CopyJsonButton({ data, title }) {
  var _s = React.useState('idle'), state = _s[0], setState = _s[1];
  function handleClick(e) {
    e.stopPropagation();
    var text;
    try { text = JSON.stringify(data, null, 2); } catch(_) { setState('fail'); return; }
    copyToClipboard(text).then(function(ok) {
      setState(ok ? 'ok' : 'fail');
      setTimeout(function() { setState('idle'); }, 2000);
    });
  }
  var label = state === 'ok' ? '✓ Copied' : state === 'fail' ? '✕ Failed' : (title || '{ } Copy JSON');
  var color = state === 'ok' ? '#4ade80' : state === 'fail' ? '#f87171' : 'var(--dim)';
  return React.createElement('button', {
    onClick: handleClick,
    title: 'Copy raw JSON payload to clipboard',
    style: {
      fontSize: 11, padding: '3px 9px', borderRadius: 4,
      border: '1px solid var(--border)', background: 'transparent',
      color: color, cursor: 'pointer', whiteSpace: 'nowrap',
      fontFamily: 'ui-monospace,monospace', transition: 'color 0.15s'
    }
  }, label);
}

/*
 * FavoriteButton — toggles a section/element as a portal favorite for the
 * active persona. Backed by /api/favorites (demo mode only — returns null
 * outside demo mode or before a persona is selected).
 *
 * Props: app, section, label, icon, url, personaId, demoMode
 */
function FavoriteButton({ app, section, label, icon, url, personaId, demoMode }) {
  var _stateH = React.useState('loading'), state = _stateH[0], setState = _stateH[1]; // loading | on | off
  var _idH    = React.useState(null),      favId = _idH[0],    setFavId = _idH[1];

  React.useEffect(function() {
    if (!personaId || !section) { setState('off'); return; }
    setState('loading');
    fetch('/api/favorites?persona=' + encodeURIComponent(personaId))
      .then(function(r) { return r.ok ? r.json() : []; })
      .then(function(favs) {
        var match = (favs || []).find(function(f) { return f.url === url; });
        if (match) { setFavId(match.id); setState('on'); }
        else { setFavId(null); setState('off'); }
      })
      .catch(function() { setState('off'); });
  }, [app, section, url, personaId]);

  function toggle(e) {
    e.stopPropagation();
    if (!personaId || state === 'loading') return;
    setState('loading');
    if (favId) {
      fetch('/api/favorites/' + encodeURIComponent(favId) + '?persona=' + encodeURIComponent(personaId), { method: 'DELETE' })
        .then(function(r) { if (r.ok) { setFavId(null); setState('off'); } else { setState('on'); } })
        .catch(function() { setState('on'); });
    } else {
      fetch('/api/favorites?persona=' + encodeURIComponent(personaId), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ app: app, section: section, label: label, icon: icon, url: url }),
      })
        .then(function(r) { return r.ok ? r.json() : Promise.reject(r.status); })
        .then(function(res) { setFavId(res.id); setState('on'); })
        .catch(function() { setState('off'); });
    }
  }

  if (!personaId) return null;

  return React.createElement('button', {
    onClick: toggle,
    disabled: state === 'loading',
    title: state === 'on' ? 'Remove from My Bookmarks' : 'Add to My Bookmarks',
    style: {
      background: 'none', border: 'none', cursor: state === 'loading' ? 'default' : 'pointer',
      fontSize: 16, lineHeight: 1, padding: '2px 6px',
      color: state === 'on' ? '#34d399' : 'var(--muted)',
      opacity: state === 'loading' ? 0.5 : 1,
    },
  }, state === 'on' ? '☑' : '☐');
}

function simplePillRow(values, labelFn, fSet, setFSet) {
  var el = React.createElement;
  return el('div', { style:{ display:'flex', gap:3, flexWrap:'wrap', alignItems:'center' } },
    values.map(function(v){
      var on = fSet.has(v);
      return el('button', { key:v, onClick:function(){ setFSet(function(prev){ var n=new Set(prev); if(n.has(v)) n.delete(v); else n.add(v); return n; }); },
        style:{ fontSize:10, padding:'2px 8px', borderRadius:10, cursor:'pointer', fontWeight: on ? 700 : 400,
                border: on ? '1.5px solid var(--accent)' : '1px solid var(--border)',
                background: on ? 'rgba(96,165,250,.15)' : 'transparent', color: on ? 'var(--accent)' : 'var(--muted)' } }, labelFn(v)); }),
    fSet.size > 0 && el('button', { onClick:function(){ setFSet(new Set()); },
      style:{ fontSize:10, padding:'2px 8px', borderRadius:4, border:'1px solid var(--border)', background:'transparent', color:'var(--dim)', cursor:'pointer' } }, 'clear'));
}

/* ── List filter / sort controls for card-shaped lists ──────────────────────
   Tables use thSortable + applySort above (click a header). Card lists have no
   headers, so they get a filter box + sort <select> instead:

     var lc = useListControls('name');            // initial sort key
     var rows = listSortBy(items.filter(function(it){ return listMatches(lc.query, [it.a, it.b]); }),
                           SORT_GETTERS[lc.sortKey]);
     el(ListControls, { lc: lc, sortOptions: [['name','Name'], ...], shown: rows.length, total: items.length })

   listMatches: every whitespace-separated term must appear (case-insensitive)
   somewhere in `parts` (strings, arrays of strings, null/undefined skipped).
   listSortBy: stable sort by getter (strings compared case-insensitively).
   `resetOn` clears the query when it changes (e.g. the selected type's name). */
function useListControls(initialSort, resetOn) {
  var _q = React.useState(''), query = _q[0], setQuery = _q[1];
  var _s = React.useState(initialSort || null), sortKey = _s[0], setSortKey = _s[1];
  React.useEffect(function() { setQuery(''); }, [resetOn]);
  return { query: query, setQuery: setQuery, sortKey: sortKey, setSortKey: setSortKey };
}

function listMatches(query, parts) {
  var q = (query || '').trim().toLowerCase();
  if (!q) return true;
  var hay = [].concat.apply([], (parts || []).map(function(p) { return Array.isArray(p) ? p : [p]; }))
    .filter(function(p) { return p != null; }).join(' \u0001 ').toLowerCase();
  return q.split(/\s+/).every(function(t) { return hay.indexOf(t) !== -1; });
}

function listSortBy(rows, getter) {
  if (!getter) return rows;
  return rows.map(function(r, i) { return [r, i]; }).sort(function(a, b) {
    var av = getter(a[0]), bv = getter(b[0]);
    var r = (typeof av === 'number' && typeof bv === 'number') ? av - bv
      : String(av == null ? '' : av).localeCompare(String(bv == null ? '' : bv), undefined, { sensitivity: 'base' });
    return r || a[1] - b[1];
  }).map(function(p) { return p[0]; });
}

/* ListControls props: lc (from useListControls), sortOptions ([[key,label],…],
   optional), shown/total (counts), placeholder, noun ('relationships'), and
   children appended at the right (e.g. an existing "Show inherited" toggle). */
function ListControls({ lc, sortOptions, shown, total, placeholder, noun, children }) {
  var el = React.createElement;
  var filtered = lc.query.trim() !== '';
  return el('div', { style: { display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap', marginBottom: 10 } },
    el('input', { type: 'search', placeholder: placeholder || 'Filter…', value: lc.query,
      'aria-label': placeholder || 'Filter',
      onChange: function(e) { lc.setQuery(e.target.value); },
      onKeyDown: function(e) { if (e.key === 'Escape') lc.setQuery(''); },
      style: { flex: '0 1 280px', minWidth: 160, fontSize: 12, padding: '5px 9px', borderRadius: 4, border: '1px solid var(--border)', background: 'var(--bg)', color: 'inherit', outline: 'none' } }),
    sortOptions && sortOptions.length > 1 && el('label', { style: { display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, color: 'var(--muted)' } },
      'Sort',
      el('select', { value: lc.sortKey || '', onChange: function(e) { lc.setSortKey(e.target.value); },
        style: { fontSize: 12, padding: '4px 6px', borderRadius: 4, border: '1px solid var(--border)', background: 'var(--bg)', color: 'inherit' } },
        sortOptions.map(function(o) { return el('option', { key: o[0], value: o[0] }, o[1]); }))),
    el('span', { style: { fontSize: 12, color: 'var(--muted)' } },
      filtered ? (shown + ' of ' + total + (noun ? ' ' + noun : '')) : (total + (noun ? ' ' + noun : ''))),
    children
  );
}

/* ── Global "Promise / Memento" (forLineage) toggle ──────────────────────────
 * Egeria hides elements classified Promise or Memento unless a request sets
 * forLineage. Pages where that is meaningful (Type Explorer, Tech Catalog,
 * Lineage Explorer, Data Mesh, Insights) opt in with
 *   <script>window.EGERIA_FOR_LINEAGE = true;</script>
 * before this file. They then get a small fixed toggle, default ON, remembered
 * per browser tab AND per page (sessionStorage keyed by page path) -- it applies to
 * the instance you are looking at, not the whole app; egeriaFetch sends X-Egeria-For-Lineage: true while it is on
 * and the server (egeria_auth.py) applies it to every Egeria call in that
 * request. Operations and Audit don't opt in, so they never send it.
 * Toggling reloads the page so every view refetches under the new setting. */
var EGERIA_FOR_LINEAGE_KEY = 'egeria-for-lineage:' + location.pathname;

function egeriaForLineageOn() {
  if (!window.EGERIA_FOR_LINEAGE) return false;
  try { return sessionStorage.getItem(EGERIA_FOR_LINEAGE_KEY) !== 'false'; } catch (e) { return true; }
}

// Pages can hide/show the toggle as the user moves between views (the Explorer hides it
// on its home page and docs-style sections).
window.egeriaForLineageToggleVisible = function(show) {
  window.EGERIA_FOR_LINEAGE_VISIBLE = !!show;
  var el = document.getElementById('egeria-for-lineage-toggle');
  if (el) el.style.display = show ? 'flex' : 'none';
  window.dispatchEvent(new CustomEvent('egeria-for-lineage-visible', { detail: { show: !!show } }));
};

// Flip forLineage and reload so every view refetches under the new setting.
function egeriaForLineageSet(on) {
  try { sessionStorage.setItem(EGERIA_FOR_LINEAGE_KEY, on ? 'true' : 'false'); } catch (e) {}
  // A SPA may register window.egeriaNavSnapshot() -> {hash, query}; encode it in the
  // URL first so the reload comes back to the same view instead of the home page.
  try {
    var snap = window.egeriaNavSnapshot && window.egeriaNavSnapshot();
    if (snap) {
      var qp = new URLSearchParams(location.search);
      Object.keys(snap.query || {}).forEach(function(k) {
        var v = snap.query[k];
        if (v === null || v === undefined || v === '') qp.delete(k); else qp.set(k, v);
      });
      var qs = qp.toString();
      history.replaceState(null, '', location.pathname + (qs ? '?' + qs : '') + (snap.hash ? '#' + snap.hash : location.hash));
    }
  } catch (e) {}
  location.reload();
}

(function mountForLineageToggle() {
  function mount() {
    if (!window.EGERIA_FOR_LINEAGE || document.getElementById('egeria-for-lineage-toggle')) return;
    // Pages with the shared app bar show it there (ForLineageToggle in AppHeader);
    // this floating copy is only a fallback for any page that doesn't.
    if (window.EGERIA_FOR_LINEAGE_IN_HEADER || document.querySelector('.eg-appbar')) return;
    var label = document.createElement('label');
    label.id = 'egeria-for-lineage-toggle';
    label.title = 'Include elements classified as Promise or Memento, which Egeria hides by default (forLineage)';
    label.style.cssText = 'position:fixed;right:12px;bottom:10px;z-index:9000;display:' +
      (window.EGERIA_FOR_LINEAGE_VISIBLE === false ? 'none' : 'flex') + ';align-items:center;' +
      'gap:6px;padding:4px 10px;font-size:11px;cursor:pointer;user-select:none;border-radius:14px;' +
      'background:var(--card,#1c2230);border:1px solid var(--border,#2a3345);color:var(--muted,#9aa4b5);' +
      'box-shadow:0 1px 4px rgba(0,0,0,.25);';
    var box = document.createElement('input');
    box.type = 'checkbox';
    box.checked = egeriaForLineageOn();
    box.style.cssText = 'cursor:pointer;accent-color:var(--accent,#60a5fa);';
    box.addEventListener('change', function() { egeriaForLineageSet(box.checked); });
    label.appendChild(box);
    label.appendChild(document.createTextNode('Promise / Memento'));
    document.body.appendChild(label);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount); else mount();
})();

/* ── Relationship purpose (design-docs/relationship-purpose-plan.md) ─────────
 * Egeria gives every relationship TYPE a purpose (OpenMetadataRelationshipPurpose)
 * saying why the type exists. Purposes are grouped into six display families for
 * collapsible grouping; badges always show the precise purpose.
 *
 * Purpose is per type, not per relationship, so callers map a row's
 * relationshipType name to a purpose through the map from
 * GET /api/types/relationship-purposes (or seedRelationshipPurposes() when the
 * page already holds /api/types). A type with no reported purpose belongs to
 * 'unclassified' — never to 'related', even though ASSOCIATION is the enum's
 * default: the server didn't say so.
 *
 * Exposes: REL_PURPOSES, REL_PURPOSE_FAMILIES, REL_PURPOSE_CONCEPT_URL,
 *   relPurposeFamily(key), useRelationshipPurposes(creds),
 *   seedRelationshipPurposes(map, serverReportsPurpose, creds),
 *   PurposeBadge({purpose, compact}), groupByPurposeFamily(items, getTypeName, purposeOf),
 *   majorityPurposeFamily(items, getTypeName, purposeOf),
 *   PurposeFamilySection({familyKey, count}), usePurposeFamilyOpen(familyKey),
 *   relPurposeBadgeWanted(purpose, groupFamily), REL_PURPOSE_FOLD_KEY.
 * CSS vars injected here: --purpose-<familyKey> (dark on :root, light on :root.light). */

var REL_PURPOSE_CONCEPT_URL = 'https://egeria-project.org/concepts/relationship-purpose/';

// Descriptions are Egeria's own (OpenMetadataRelationshipPurpose.java).
var REL_PURPOSES = {
  STRUCTURAL:     { label: 'Structural',     family: 'composition',  anchored: true,
                    desc: 'Part of what the element is.' },
  ATTACHMENT:     { label: 'Attachment',     family: 'composition',  anchored: true,
                    desc: 'Information attached to, and owned by, the element.' },
  ASSIGNMENT:     { label: 'Assignment',     family: 'governance',
                    desc: 'Links the element to independent information that describes or governs it.' },
  MEMBERSHIP:     { label: 'Membership',     family: 'organization',
                    desc: 'Groups or organizes elements without owning them.' },
  ASSOCIATION:    { label: 'Association',    family: 'related',
                    desc: 'Relates elements that keep their own identity, often in one direction.' },
  PEER:           { label: 'Peer',           family: 'related',
                    desc: 'A purely peer link between elements of equal standing.' },
  DEFINITION:     { label: 'Definition',     family: 'design',
                    desc: 'Links a design or specification to its implementation.' },
  DEPLOYMENT:     { label: 'Deployment',     family: 'design',
                    desc: 'Where something runs or is stored.' },
  DESIGN_LINEAGE: { label: 'Design Lineage', family: 'design',
                    desc: 'How data and control are designed to flow (LineageRelationship and its subtypes).' },
  ACTION:         { label: 'Action',         family: 'operations',
                    desc: 'Information gathered so that action can be taken.' },
  ACTIVITY:       { label: 'Activity',       family: 'operations',
                    desc: 'A record of action that took place.' },
};

// Display order. Every family starts folded on element detail pages (owner
// decision 2026-11-04); the user's per-family choice is then remembered.
// The Type Explorer's reference views open every family.
var REL_PURPOSE_FAMILIES = [
  { key: 'composition',  label: 'Composition',              defaultOpen: false, color: 'var(--purpose-composition)' },
  { key: 'governance',   label: 'Governance & Description', defaultOpen: false, color: 'var(--purpose-governance)' },
  { key: 'organization', label: 'Organization',             defaultOpen: false, color: 'var(--purpose-organization)' },
  { key: 'related',      label: 'Associations',             defaultOpen: false, color: 'var(--purpose-related)' },
  { key: 'design',       label: 'Design & Deployment',      defaultOpen: false, color: 'var(--purpose-design)' },
  { key: 'operations',   label: 'Operations',               defaultOpen: false, color: 'var(--purpose-operations)' },
  { key: 'unclassified', label: 'Unclassified',             defaultOpen: false, color: 'var(--purpose-unclassified)' },
];

var _REL_PURPOSE_FAMILY_BY_KEY = {};
REL_PURPOSE_FAMILIES.forEach(function(f, i) { _REL_PURPOSE_FAMILY_BY_KEY[f.key] = Object.assign({ order: i }, f); });

function relPurposeFamily(key) {
  return _REL_PURPOSE_FAMILY_BY_KEY[key] || _REL_PURPOSE_FAMILY_BY_KEY.unclassified;
}

// Muted hue per family. Dark values are the light-on-dark tints; :root.light
// switches to darker shades so badge text keeps contrast on white panels.
(function injectRelPurposeTokens() {
  if (typeof document === 'undefined' || document.getElementById('egeria-rel-purpose-tokens')) return;
  var css =
    ':root{--purpose-composition:#2dd4bf;--purpose-governance:#a78bfa;--purpose-organization:#38bdf8;' +
    '--purpose-related:#94a3b8;--purpose-design:#4ade80;--purpose-operations:#fb7185;--purpose-unclassified:#9ca3af;}' +
    ':root.light{--purpose-composition:#0f766e;--purpose-governance:#6d28d9;--purpose-organization:#0369a1;' +
    '--purpose-related:#475569;--purpose-design:#15803d;--purpose-operations:#be123c;--purpose-unclassified:#6b7280;}';
  var el = document.createElement('style');
  el.id = 'egeria-rel-purpose-tokens';
  el.textContent = css;
  (document.head || document.documentElement).appendChild(el);
})();

// Module-level cache: one entry per "url|server", so a page fetches the map at
// most once per Egeria server. Each entry:
//   { purposes: {typeName: purpose|null} | null,
//     serverReportsPurpose: true | false | null,   // null = not known yet / fetch failed
//     error: string | null, promise, listeners: Set }
var _relPurposeCache = {};
// Default lookup for the grouping helpers when no purposeOf is passed: the
// most recently loaded map.
var _relPurposeLatest = { purposeOf: function() { return null; } };

function _relPurposeKey(creds) {
  return ((creds && creds.url) || '') + '|' + ((creds && creds.server) || '');
}

function _relPurposeEntry(creds) {
  var k = _relPurposeKey(creds);
  if (!_relPurposeCache[k]) {
    _relPurposeCache[k] = { purposes: null, serverReportsPurpose: null, error: null, promise: null, listeners: new Set() };
  }
  return _relPurposeCache[k];
}

function _relPurposeNotify(entry) {
  entry.listeners.forEach(function(fn) { try { fn(); } catch (e) {} });
}

/* Seed the map from data the page already holds, so it never makes the extra
 * request. `map` may be {typeName: 'STRUCTURAL'} or the /api/types
 * `relationships` dict ({typeName: {relationshipPurpose: ...}}). When
 * serverReportsPurpose is omitted it is derived: true if any type has one. */
function seedRelationshipPurposes(map, serverReportsPurpose, creds) {
  var entry = _relPurposeEntry(creds);
  var purposes = {};
  Object.keys(map || {}).forEach(function(name) {
    var v = map[name];
    if (v && typeof v === 'object') v = v.relationshipPurpose;
    purposes[name] = (v && REL_PURPOSES[v]) ? v : null;
  });
  entry.purposes = purposes;
  entry.serverReportsPurpose = (serverReportsPurpose != null)
    ? !!serverReportsPurpose
    : Object.keys(purposes).some(function(n) { return purposes[n] != null; });
  entry.error = null;
  entry.promise = entry.promise || Promise.resolve();
  _relPurposeLatest.purposeOf = function(typeName) { return (typeName && purposes[typeName]) || null; };
  _relPurposeNotify(entry);
}

function _loadRelationshipPurposes(creds) {
  var entry = _relPurposeEntry(creds);
  if (entry.promise) return entry.promise;
  var url = '/api/types/relationship-purposes';
  var req = (creds && typeof egeriaFetch === 'function') ? egeriaFetch(url, creds) : fetch(url);
  entry.promise = req.then(function(r) {
    if (!r.ok) throw new Error('HTTP ' + r.status);
    return r.json();
  }).then(function(body) {
    seedRelationshipPurposes((body && body.purposes) || {}, body && body.serverReportsPurpose, creds);
  }).catch(function(err) {
    // A failed lookup is NOT "the server reports no purposes": leave
    // serverReportsPurpose null and let the next mount retry.
    entry.error = String((err && err.message) || err);
    entry.promise = null;
    _relPurposeNotify(entry);
  });
  return entry.promise;
}

/* Hook: { ready, error, serverReportsPurpose, purposeOf(typeName), familyOf(typeName) }.
 * ready is false until the map has loaded (or failed — then error is set and
 * serverReportsPurpose stays null). Callers should keep their flat layout until
 * ready && serverReportsPurpose === true. */
function useRelationshipPurposes(creds) {
  var entry = _relPurposeEntry(creds);
  var _t = React.useState(0), bump = _t[1];
  React.useEffect(function() {
    var fn = function() { bump(function(n) { return n + 1; }); };
    entry.listeners.add(fn);
    if (!entry.purposes) _loadRelationshipPurposes(creds);
    return function() { entry.listeners.delete(fn); };
  }, [entry]);
  var purposes = entry.purposes;
  function purposeOf(typeName) {
    return (purposes && typeName && purposes[typeName]) || null;
  }
  return {
    ready: !!purposes || !!entry.error,
    error: entry.error,
    serverReportsPurpose: entry.serverReportsPurpose,
    purposeOf: purposeOf,
    familyOf: function(typeName) {
      var p = purposeOf(typeName);
      return p ? REL_PURPOSES[p].family : 'unclassified';
    },
  };
}

function _familyKeyOf(item, getTypeName, purposeOf) {
  var p = (purposeOf || _relPurposeLatest.purposeOf)(getTypeName(item));
  return (p && REL_PURPOSES[p]) ? REL_PURPOSES[p].family : 'unclassified';
}

/* Split items into [{ family, items }] in display order; empty families are
 * dropped. Item order within a family is preserved, so sort first. */
function groupByPurposeFamily(items, getTypeName, purposeOf) {
  var buckets = {};
  (items || []).forEach(function(item) {
    var k = _familyKeyOf(item, getTypeName, purposeOf);
    (buckets[k] = buckets[k] || []).push(item);
  });
  return REL_PURPOSE_FAMILIES
    .filter(function(f) { return buckets[f.key]; })
    .map(function(f) { return { family: relPurposeFamily(f.key), items: buckets[f.key] }; });
}

/* Family key covering most of `items` — for placing one mixed-purpose group
 * (e.g. a pyegeria response key) under a single family. Ties go to the family
 * earlier in display order. Returns 'unclassified' for an empty list. */
function majorityPurposeFamily(items, getTypeName, purposeOf) {
  var counts = {};
  (items || []).forEach(function(item) {
    var k = _familyKeyOf(item, getTypeName, purposeOf);
    counts[k] = (counts[k] || 0) + 1;
  });
  var best = 'unclassified', bestN = 0;
  REL_PURPOSE_FAMILIES.forEach(function(f) {
    if ((counts[f.key] || 0) > bestN) { best = f.key; bestN = counts[f.key]; }
  });
  return best;
}

/* Small badge for one precise purpose; renders nothing for an unknown purpose
 * (no fake default). Tooltip = Egeria's description, plus the anchored-graph
 * note for STRUCTURAL / ATTACHMENT. */
function PurposeBadge({ purpose, compact }) {
  var info = purpose && REL_PURPOSES[purpose];
  if (!info) return null;
  var color = relPurposeFamily(info.family).color;
  var tip = info.label + ' — ' + info.desc +
    (info.anchored ? '\nPart of the anchored graph: anchor operations (delete, copy, scope checks) follow it.' : '');
  return React.createElement('span', {
    title: tip,
    style: {
      display: 'inline-block', flexShrink: 0, whiteSpace: 'nowrap',
      fontSize: compact ? 9 : 10, fontWeight: 600, letterSpacing: '0.02em',
      padding: compact ? '0 5px' : '1px 6px', borderRadius: 3, lineHeight: 1.5,
      color: color, border: '1px solid ' + color,
      background: 'color-mix(in srgb, ' + color + ' 12%, transparent)',
    }
  }, info.label);
}

/* Fold state per purpose family, shared by every panel and app in this
 * browser: opening Composition once opens it everywhere until closed again.
 * Defaults come from REL_PURPOSE_FAMILIES (all folded). */
var REL_PURPOSE_FOLD_KEY = 'egeria-rel-purpose-open';

function _readRelPurposeFold() {
  try { return JSON.parse(localStorage.getItem(REL_PURPOSE_FOLD_KEY) || '{}') || {}; } catch (e) { return {}; }
}

function usePurposeFamilyOpen(familyKey) {
  var fam = relPurposeFamily(familyKey);
  var _s = React.useState(function() {
    var saved = _readRelPurposeFold()[fam.key];
    return (typeof saved === 'boolean') ? saved : !!fam.defaultOpen;
  });
  var open = _s[0], setOpen = _s[1];
  function toggle() {
    var next = !open;
    setOpen(next);
    try {
      var all = _readRelPurposeFold();
      all[fam.key] = next;
      localStorage.setItem(REL_PURPOSE_FOLD_KEY, JSON.stringify(all));
    } catch (e) {}
  }
  return [open, toggle];
}

/* One purpose family on a detail page: a foldable header in the family hue
 * with its item count, fold state remembered per family. */
function PurposeFamilySection({ familyKey, count, children }) {
  var fam = relPurposeFamily(familyKey);
  var _o = usePurposeFamilyOpen(fam.key), open = _o[0], toggle = _o[1];
  return React.createElement('div', { 'data-purpose-family': fam.key, style: { borderTop: '1px solid var(--border)' } },
    React.createElement('div', {
      onClick: toggle,
      role: 'button',
      'aria-expanded': open,
      style: { display: 'flex', alignItems: 'center', gap: 8, padding: '8px 4px', cursor: 'pointer', userSelect: 'none',
               fontSize: 11, fontWeight: 700, letterSpacing: '0.05em', textTransform: 'uppercase', color: fam.color }
    },
      React.createElement(FoldTriangle, { open: open, style: { color: fam.color } }),
      React.createElement('span', { style: { width: 8, height: 8, borderRadius: 2, background: fam.color, display: 'inline-block' } }),
      fam.label,
      (count != null) && React.createElement('span', { style: { color: 'var(--dim)', fontWeight: 600 } }, '(' + count + ')')
    ),
    open && React.createElement('div', { style: { padding: '0 0 6px 14px' } }, children)
  );
}

/* Should a related-element row show its purpose badge? (Plan §5 Q3.)
 * Outside any family group (groupFamily null) the purpose isn't shown
 * anywhere else, so yes. Inside a group: only when the row's family holds
 * more than one purpose, or the row is a minority row whose family differs
 * from the group's. */
var _REL_PURPOSES_PER_FAMILY = {};
Object.keys(REL_PURPOSES).forEach(function(p) {
  var f = REL_PURPOSES[p].family;
  _REL_PURPOSES_PER_FAMILY[f] = (_REL_PURPOSES_PER_FAMILY[f] || 0) + 1;
});

function relPurposeBadgeWanted(purpose, groupFamily) {
  var info = purpose && REL_PURPOSES[purpose];
  if (!info) return false;
  if (!groupFamily) return true;
  return info.family !== groupFamily || _REL_PURPOSES_PER_FAMILY[info.family] > 1;
}

/* ── Related-element relationship sections (shared by Explorer + Data Mesh) ──
 * Moved from type-explorer.html (D3 of relationship-purpose-plan.md) so every
 * app renders relationship groups, purpose families and badges the same way.
 *
 *   RelatedElementRowBase({item, purpose, groupFamily, actions}) — one row:
 *     name, contact value, description, relationship/element type badges,
 *     purpose badge (relPurposeBadgeWanted), then the app's `actions`.
 *   RelationshipSection({title, items, onNavigateToElement, groupFamily, Row})
 *     — one foldable, filterable group (filter/sort above REL_SECTION_FILTER_MIN).
 *   GenericRelationshipsSection({relationships, onNavigateToElement, skip,
 *     groupByPurpose, Row, titleOf}) — every non-empty group of a backend
 *     `relationships` dict ({key: [relatedElement, ...]}, see
 *     common_serialize.py::_generic_relationships), grouped into purpose
 *     families once the purpose map is ready.
 *
 * Row component: an explicit `Row` prop, else RelationshipUI.Row (an app
 * registers its own once, e.g. the Explorer's type-aware navigation), else
 * the default row, whose "View →" shows whenever onNavigateToElement is given. */
var RelationshipUI = { Row: null };

var REL_PURPOSE_NONE_HINT = "This Egeria server doesn't report relationship purposes, so relationships aren't grouped.";

// The name block shrinks; badges + actions form one right-aligned group that
// wraps under the name when the pane is too narrow, rather than overflowing
// (and clipping the "View →" button) in narrow panes such as Data Mesh's.
function RelatedElementRowBase({ item, purpose, groupFamily, actions }) {
  return React.createElement('div', {
      style: { display: 'flex', flexWrap: 'wrap', alignItems: 'flex-start', gap: 8, fontSize: 13, padding: '6px 0', borderTop: '1px solid var(--border)' },
      title: item.description || '',
    },
    React.createElement('div', { style: { flex: '1 1 180px', minWidth: 0, overflowWrap: 'anywhere' } },
      React.createElement('div', null, item.displayName || item.qualifiedName),
      item.contactMethodValue && React.createElement('div', { style: { fontSize: 12, color: 'var(--fg)', marginTop: 2, fontFamily: 'ui-monospace,monospace' } }, item.contactMethodValue),
      item.description && React.createElement('div', { style: { fontSize: 11, color: 'var(--dim)', marginTop: 2 } }, item.description)
    ),
    React.createElement('div', { style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'flex-end', gap: 8, marginLeft: 'auto', maxWidth: '100%' } },
      item.relationshipType && React.createElement('span', { className: 'badge', title: 'Relationship type', style: { fontSize: 9, background: 'rgba(251,191,36,.1)', color: '#fbbf24', border: '0.5px solid rgba(251,191,36,.25)', flexShrink: 0 } }, item.relationshipType),
      relPurposeBadgeWanted(purpose, groupFamily) && React.createElement(PurposeBadge, { purpose: purpose, compact: true }),
      item.typeName && React.createElement('span', { className: 'badge', title: 'Element type', style: { fontSize: 9, background: 'rgba(99,102,241,.1)', color: '#818cf8', border: '0.5px solid rgba(99,102,241,.25)', flexShrink: 0 } }, item.typeName),
      actions
    )
  );
}

function _defaultRelatedElementRow({ item, onNavigateToElement, purpose, groupFamily }) {
  return React.createElement(RelatedElementRowBase, {
    item: item, purpose: purpose, groupFamily: groupFamily,
    actions: onNavigateToElement && React.createElement('button', {
      onClick: function() { onNavigateToElement(item); },
      style: { flexShrink: 0, padding: '2px 8px', borderRadius: 4, border: '1px solid rgba(94,234,212,.4)', background: 'rgba(94,234,212,.1)', color: '#5eead4', cursor: 'pointer', fontSize: 11 },
    }, 'View →'),
  });
}

var REL_SECTION_FILTER_MIN = 8;
var REL_SECTION_SORTS = {
  name: function(it) { return it.displayName || it.qualifiedName || ''; },
  type: function(it) { return it.typeName || ''; },
  rel:  function(it) { return it.relationshipType || ''; },
};

function RelationshipSection({ title, items, onNavigateToElement, groupFamily, Row }) {
  var lc = useListControls('name');
  var rp = useRelationshipPurposes(React.useContext(CredContext));
  if (!items || !items.length) return null;
  var RowC = Row || RelationshipUI.Row || _defaultRelatedElementRow;
  var withControls = items.length > REL_SECTION_FILTER_MIN;
  var sorted = listSortBy(items.filter(function(it) {
    return listMatches(lc.query, [it.displayName, it.qualifiedName, it.description, it.typeName, it.relationshipType]);
  }), REL_SECTION_SORTS[lc.sortKey]);
  return React.createElement(Collapsible, { title: title, count: items.length, defaultOpen: true },
    withControls && React.createElement(ListControls, {
      lc: lc, shown: sorted.length, total: items.length, placeholder: 'Filter ' + String(title).toLowerCase() + '…',
      sortOptions: [['name', 'Name'], ['type', 'Element type'], ['rel', 'Relationship type']],
    }),
    sorted.length === 0 && React.createElement('div', { style: { fontSize: 12, color: 'var(--dim)', fontStyle: 'italic', padding: '4px 0' } }, 'No entries match the filter.'),
    sorted.map(function(item) {
      return React.createElement(RowC, {
        key: item.guid, item: item, onNavigateToElement: onNavigateToElement,
        purpose: rp.purposeOf(item.relationshipType), groupFamily: groupFamily || null,
      });
    })
  );
}

function relTitleCase(key) {
  var s = String(key).replace(/([a-z0-9])([A-Z])/g, '$1 $2').replace(/_/g, ' ');
  return s.charAt(0).toUpperCase() + s.slice(1);
}

/* Purpose families (plan D1): once the purpose map is ready, each key group
 * sits under the family of the MAJORITY of its rows (ties: earlier family) —
 * never split, so a pyegeria label shows in one place; minority rows keep a
 * visible badge. Until the map is ready, or if the lookup failed, the flat
 * layout renders (no layout flash, no false claim). A server reporting no
 * purposes keeps the flat layout plus a one-line hint. groupByPurpose={false}
 * opts out. */
function GenericRelationshipsSection({ relationships, onNavigateToElement, skip, groupByPurpose, Row, titleOf }) {
  var rp = useRelationshipPurposes(React.useContext(CredContext));
  if (!relationships) return null;
  var skipSet = new Set(skip || []);
  var keys = Object.keys(relationships).filter(function(k) { return !skipSet.has(k) && relationships[k] && relationships[k].length > 0; });
  if (keys.length === 0) return null;
  function section(k, family) {
    return React.createElement(RelationshipSection, {
      key: k, title: (titleOf || relTitleCase)(k),
      items: relationships[k], onNavigateToElement: onNavigateToElement,
      groupFamily: family || null, Row: Row,
    });
  }
  var grouped = groupByPurpose !== false && rp.ready && rp.serverReportsPurpose === true;
  if (!grouped) {
    return React.createElement(React.Fragment, null,
      groupByPurpose !== false && rp.serverReportsPurpose === false && React.createElement('div', {
        style: { fontSize: 11, color: 'var(--dim)', fontStyle: 'italic', padding: '6px 4px' }
      }, REL_PURPOSE_NONE_HINT),
      keys.map(function(k) { return section(k, null); })
    );
  }
  var byFamily = {};
  keys.forEach(function(k) {
    var f = majorityPurposeFamily(relationships[k], function(it) { return it.relationshipType; }, rp.purposeOf);
    (byFamily[f] = byFamily[f] || []).push(k);
  });
  return React.createElement(React.Fragment, null,
    REL_PURPOSE_FAMILIES.filter(function(f) { return byFamily[f.key]; }).map(function(f) {
      var famKeys = byFamily[f.key];
      var count = famKeys.reduce(function(n, k) { return n + relationships[k].length; }, 0);
      return React.createElement(PurposeFamilySection, { key: f.key, familyKey: f.key, count: count },
        famKeys.map(function(k) { return section(k, f.key); }));
    })
  );
}

/* ── Classification purpose ──────────────────────────────────────────────────
 * Egeria gives every classification TYPE a purpose (OpenMetadataClassificationPurpose,
 * https://egeria-project.org/concepts/classification-purpose/) saying why the
 * type exists. It is its own six-value enum, not the relationship one, and six
 * groups are few enough that each purpose is its own group (no families).
 *
 * Purpose is per type: callers map a classification's typeName through the map
 * from GET /api/types/classification-purposes (or seedClassificationPurposes()
 * when the page already holds /api/types). Three different answers stay
 * distinct:
 *   - a recognised purpose (one of the six);
 *   - "Purpose not recognised by this Portal: X" — the server sent a value
 *     this Portal doesn't know (say a seventh purpose added to Egeria later);
 *   - "No purpose reported" — the server sent none. Never CATEGORY, Egeria's
 *     enum default, which would claim something the server never said.
 * Group keys: the purpose constant, '__unrec:<raw value>', or '__none'.
 * A server that reports no purposes at all gets a one-line hint and the flat
 * list, never empty groups.
 *
 * Exports (globals):
 *   CLS_PURPOSES, CLS_PURPOSE_ORDER, CLS_PURPOSE_CONCEPT_URL, CLS_PURPOSE_NONE_HINT,
 *   clsPurposeInfo(purpose), clsPurposeKey(purpose, unrecognised), clsPurposeInfoForKey(key),
 *   seedClassificationPurposes(map, serverReportsPurpose, creds, unrecognised),
 *   useClassificationPurposes(creds),
 *   groupByClassificationPurpose(items, getTypeName, purposeOf, unrecognisedOf),
 *   ClsPurposeBadge({purpose, compact}), ClsPurposeChips({keys, counts, selected, onToggle, onClear}),
 *   useClsPurposeOpen(key, defaultOpen), CLS_PURPOSE_FOLD_KEY.
 * CSS vars injected here: --cls-purpose-<key> (dark on :root, light on :root.light). */

var CLS_PURPOSE_CONCEPT_URL = 'https://egeria-project.org/concepts/classification-purpose/';
var CLS_PURPOSE_NONE_HINT = "This Egeria server doesn't report classification purposes, so classifications aren't grouped.";

// Descriptions are Egeria's own (OpenMetadataClassificationPurpose.java).
var CLS_PURPOSES = {
  GOVERNANCE:                { label: 'Governance',                key: 'governance',
                               desc: 'Describes the governance characteristics of the element, such as its owner, confidentiality, criticality, or retention, which determine the governance actions that are appropriate.' },
  GOVERNANCE_IMPLEMENTATION: { label: 'Governance Implementation', key: 'govimpl',
                               desc: 'Identifies the element as a place where governance is implemented, such as a control, verification, or enforcement point, or a policy management point.' },
  CATEGORY:                  { label: 'Category',                  key: 'category',
                               desc: 'Refines the kind of element, such as the kind of project, collection, location, log, or glossary term.' },
  DESCRIPTIVE:               { label: 'Descriptive',               key: 'descriptive',
                               desc: 'Adds detail about the shape or encoding of the data that the element describes, such as a primary key or a calculated value.' },
  ANALYTICAL:                { label: 'Analytical',                key: 'analytical',
                               desc: "Statistics and profiles gathered about the element and its use, typically maintained by Egeria's own services such as the nanny connectors." },
  MANAGEMENT:                { label: 'Management',                key: 'management',
                               desc: 'Used by Egeria to manage the element, for example its anchor, zone membership, template status, or whether it is a memento or a known duplicate.' },
};
// Display order: what a reader acts on first (governance), then what the
// element is, then Egeria's own bookkeeping. Unclassified always last.
var CLS_PURPOSE_ORDER = ['GOVERNANCE', 'GOVERNANCE_IMPLEMENTATION', 'CATEGORY', 'DESCRIPTIVE', 'ANALYTICAL', 'MANAGEMENT'];
Object.keys(CLS_PURPOSES).forEach(function(p) { CLS_PURPOSES[p].color = 'var(--cls-purpose-' + CLS_PURPOSES[p].key + ')'; });
var _CLS_NO_PURPOSE = { label: 'No purpose reported', key: 'unclassified', color: 'var(--cls-purpose-unclassified)',
                        desc: 'The server reports no purpose for these classification types.' };

/* Info for a purpose constant; the "No purpose reported" entry for null. */
function clsPurposeInfo(purpose) {
  return (purpose && CLS_PURPOSES[purpose]) || _CLS_NO_PURPOSE;
}

/* Group key for one type: its recognised purpose, '__unrec:<raw>' when the
 * server sent a value this Portal doesn't know, else '__none'. */
function clsPurposeKey(purpose, unrecognised) {
  if (purpose && CLS_PURPOSES[purpose]) return purpose;
  if (unrecognised != null && unrecognised !== '') return '__unrec:' + unrecognised;
  return '__none';
}

/* Info (label, desc, colour, fold key) for a group key from clsPurposeKey. */
function clsPurposeInfoForKey(key) {
  if (key && key.indexOf('__unrec:') === 0) {
    var raw = key.slice(8);
    return { label: 'Not recognised: ' + raw, key: 'unrecognised', raw: raw, color: 'var(--cls-purpose-unclassified)',
             desc: 'Purpose not recognised by this Portal: ' + raw + '. The server reports it, but this Portal ' +
                   "doesn't know it yet (it may be newer than the Portal)." };
  }
  return clsPurposeInfo(key === '__none' ? null : key);
}

(function injectClsPurposeTokens() {
  if (typeof document === 'undefined' || document.getElementById('egeria-cls-purpose-tokens')) return;
  var css =
    ':root{--cls-purpose-governance:#a78bfa;--cls-purpose-govimpl:#f472b6;--cls-purpose-category:#38bdf8;' +
    '--cls-purpose-descriptive:#4ade80;--cls-purpose-analytical:#fbbf24;--cls-purpose-management:#94a3b8;--cls-purpose-unclassified:#9ca3af;}' +
    ':root.light{--cls-purpose-governance:#6d28d9;--cls-purpose-govimpl:#be185d;--cls-purpose-category:#0369a1;' +
    '--cls-purpose-descriptive:#15803d;--cls-purpose-analytical:#b45309;--cls-purpose-management:#475569;--cls-purpose-unclassified:#6b7280;}';
  var el = document.createElement('style');
  el.id = 'egeria-cls-purpose-tokens';
  el.textContent = css;
  (document.head || document.documentElement).appendChild(el);
})();

// One cache entry per "url|server", same shape as the relationship one:
//   { purposes: {typeName: purpose|null} | null,
//     serverReportsPurpose: true | false | null,   // null = not known yet / fetch failed
//     error, promise, listeners }
var _clsPurposeCache = {};

function _clsPurposeEntry(creds) {
  var k = ((creds && creds.url) || '') + '|' + ((creds && creds.server) || '');
  if (!_clsPurposeCache[k]) {
    _clsPurposeCache[k] = { purposes: null, unrecognised: {}, serverReportsPurpose: null, error: null, promise: null, listeners: new Set() };
  }
  return _clsPurposeCache[k];
}

function _clsPurposeNotify(entry) {
  entry.listeners.forEach(function(fn) { try { fn(); } catch (e) {} });
}

/* Seed the map from data the page already holds. `map` may be
 * {typeName: 'GOVERNANCE'} (the endpoint's `purposes`, with its
 * `unrecognised` dict passed as the 4th argument) or the /api/types
 * `classifications` dict ({typeName: {classificationPurpose,
 * classificationPurposeUnrecognised}}). A string this page doesn't know is
 * kept as unrecognised, never dropped to "none". When serverReportsPurpose is
 * omitted it is derived: true if any type has a purpose value of any kind. */
function seedClassificationPurposes(map, serverReportsPurpose, creds, unrecognised) {
  var entry = _clsPurposeEntry(creds);
  var purposes = {}, unrec = {};
  Object.keys(unrecognised || {}).forEach(function(name) {
    if (unrecognised[name] != null && unrecognised[name] !== '') unrec[name] = String(unrecognised[name]);
  });
  Object.keys(map || {}).forEach(function(name) {
    var v = map[name], raw = null;
    if (v && typeof v === 'object') { raw = v.classificationPurposeUnrecognised; v = v.classificationPurpose; }
    if (v && CLS_PURPOSES[v]) { purposes[name] = v; return; }
    purposes[name] = null;
    if (typeof v === 'string' && v) raw = v;           // a value the backend knew but this page doesn't
    if (raw != null && raw !== '') unrec[name] = String(raw);
  });
  entry.purposes = purposes;
  entry.unrecognised = unrec;
  entry.serverReportsPurpose = (serverReportsPurpose != null)
    ? !!serverReportsPurpose
    : (Object.keys(purposes).some(function(n) { return purposes[n] != null; }) || Object.keys(unrec).length > 0);
  entry.error = null;
  entry.promise = entry.promise || Promise.resolve();
  _clsPurposeNotify(entry);
}

function _loadClassificationPurposes(creds) {
  var entry = _clsPurposeEntry(creds);
  if (entry.promise) return entry.promise;
  var url = '/api/types/classification-purposes';
  var req = (creds && typeof egeriaFetch === 'function') ? egeriaFetch(url, creds) : fetch(url);
  entry.promise = req.then(function(r) {
    if (!r.ok) throw new Error('HTTP ' + r.status);
    return r.json();
  }).then(function(body) {
    seedClassificationPurposes((body && body.purposes) || {}, body && body.serverReportsPurpose, creds, body && body.unrecognised);
  }).catch(function(err) {
    // A failed lookup is NOT "the server reports no purposes": leave
    // serverReportsPurpose null (flat list, no hint) and let the next mount retry.
    entry.error = String((err && err.message) || err);
    entry.promise = null;
    _clsPurposeNotify(entry);
  });
  return entry.promise;
}

/* Hook: { ready, error, serverReportsPurpose, purposeOf(typeName),
 * unrecognisedOf(typeName) }. Keep the flat layout until
 * ready && serverReportsPurpose === true. */
function useClassificationPurposes(creds) {
  var entry = _clsPurposeEntry(creds);
  var _t = React.useState(0), bump = _t[1];
  React.useEffect(function() {
    var fn = function() { bump(function(n) { return n + 1; }); };
    entry.listeners.add(fn);
    if (!entry.purposes) _loadClassificationPurposes(creds);
    return function() { entry.listeners.delete(fn); };
  }, [entry]);
  var purposes = entry.purposes;
  return {
    ready: !!purposes || !!entry.error,
    error: entry.error,
    serverReportsPurpose: entry.serverReportsPurpose,
    purposeOf: function(typeName) { return (purposes && typeName && purposes[typeName]) || null; },
    unrecognisedOf: function(typeName) { return (typeName && entry.unrecognised[typeName]) || null; },
  };
}

/* Split items into [{ key, purpose, info, items }]: CLS_PURPOSE_ORDER, then
 * one group per unrecognised value (A–Z), then "No purpose reported"; empty
 * groups are dropped. purpose is the recognised constant or null. Item order
 * within a group is preserved, so sort first. */
function groupByClassificationPurpose(items, getTypeName, purposeOf, unrecognisedOf) {
  var buckets = {};
  (items || []).forEach(function(item) {
    var n = getTypeName(item);
    var k = clsPurposeKey(purposeOf(n), unrecognisedOf ? unrecognisedOf(n) : null);
    (buckets[k] = buckets[k] || []).push(item);
  });
  var unrecKeys = Object.keys(buckets).filter(function(k) { return k.indexOf('__unrec:') === 0; }).sort();
  return CLS_PURPOSE_ORDER.concat(unrecKeys, ['__none'])
    .filter(function(k) { return buckets[k]; })
    .map(function(k) {
      return { key: k, purpose: CLS_PURPOSES[k] ? k : null, info: clsPurposeInfoForKey(k), items: buckets[k] };
    });
}

/* Small badge for one purpose; renders nothing for null/unknown (no fake default). */
function ClsPurposeBadge({ purpose, compact }) {
  var info = purpose && CLS_PURPOSES[purpose];
  if (!info) return null;
  return React.createElement('span', {
    title: info.label + ' — ' + info.desc,
    style: {
      display: 'inline-block', flexShrink: 0, whiteSpace: 'nowrap',
      fontSize: compact ? 9 : 10, fontWeight: 600, letterSpacing: '0.02em',
      padding: compact ? '0 5px' : '1px 6px', borderRadius: 3, lineHeight: 1.5,
      color: info.color, border: '1px solid ' + info.color,
      background: 'color-mix(in srgb, ' + info.color + ' 12%, transparent)',
    }
  }, info.label);
}

/* Multi-select purpose filter chips. keys: group keys present (clsPurposeKey);
 * counts: key -> number of rows. */
function ClsPurposeChips({ keys, counts, selected, onToggle, onClear }) {
  return React.createElement('div', {
      style: { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 6, margin: '0 0 10px' }
    },
    React.createElement('span', { style: { fontSize: 11, color: 'var(--muted)' } }, 'Purpose'),
    keys.map(function(k) {
      var info = clsPurposeInfoForKey(k);
      var on = selected.has(k);
      return React.createElement('button', {
        key: k, onClick: function() { onToggle(k); }, title: info.desc, 'aria-pressed': on,
        style: {
          fontSize: 11, padding: '1px 8px', borderRadius: 10, cursor: 'pointer',
          border: '1px solid ' + info.color, color: on ? 'var(--bg)' : info.color,
          background: on ? info.color : 'transparent', fontWeight: on ? 700 : 500
        }
      }, info.label, ' ', counts[k]);
    }),
    selected.size > 0 && React.createElement('button', {
      onClick: onClear,
      style: { fontSize: 11, background: 'none', border: 'none', color: 'var(--accent)', cursor: 'pointer', padding: 0 }
    }, 'Clear'));
}

/* Fold state per purpose group, shared by every panel and app in this browser
 * (like the relationship families, but its own key). */
var CLS_PURPOSE_FOLD_KEY = 'egeria-cls-purpose-open';

function useClsPurposeOpen(key, defaultOpen) {
  var _s = React.useState(function() {
    try {
      var saved = (JSON.parse(localStorage.getItem(CLS_PURPOSE_FOLD_KEY) || '{}') || {})[key];
      if (typeof saved === 'boolean') return saved;
    } catch (e) {}
    return !!defaultOpen;
  });
  var open = _s[0], setOpen = _s[1];
  function toggle() {
    var next = !open;
    setOpen(next);
    try {
      var all = JSON.parse(localStorage.getItem(CLS_PURPOSE_FOLD_KEY) || '{}') || {};
      all[key] = next;
      localStorage.setItem(CLS_PURPOSE_FOLD_KEY, JSON.stringify(all));
    } catch (e) {}
  }
  return [open, toggle];
}

/* One purpose group inside an element's Classifications section: a foldable
 * header in the purpose hue with its count. Open by default, because the
 * Classifications section around it already starts folded. */
function ClsPurposeGroup({ groupKey, count, children }) {
  var info = clsPurposeInfoForKey(groupKey);
  var _o = useClsPurposeOpen(info.key, true), open = _o[0], toggle = _o[1];
  return React.createElement('div', { 'data-cls-purpose': info.key, style: { marginBottom: 4 } },
    React.createElement('div', {
      onClick: toggle, role: 'button', 'aria-expanded': open, title: info.desc,
      style: { display: 'flex', alignItems: 'center', gap: 6, padding: '4px 0', cursor: 'pointer', userSelect: 'none',
               fontSize: 10, fontWeight: 700, letterSpacing: '0.05em', textTransform: 'uppercase', color: info.color }
    },
      React.createElement(FoldTriangle, { open: open, size: 10, style: { color: info.color } }),
      React.createElement('span', { style: { width: 8, height: 8, borderRadius: 2, background: info.color, display: 'inline-block' } }),
      info.label,
      React.createElement('span', { style: { color: 'var(--dim)', fontWeight: 600 } }, '(' + count + ')')
    ),
    open && React.createElement('div', { style: { paddingLeft: 12 } }, children)
  );
}

/* -- Egeria 6.4 (odpi/egeria#9463): helpers every 6.4 card shares ---------------
 * Used by the Explorer's Decision card (type-explorer.html), The Catalog's Configuration
 * Value and Models and Runs cards (tech-catalog.html), and by
 * E64RelatedPanel, the 6.4 rows on any element's existing card (the Explorer's cards
 * and The Catalog's asset card). Backend: e64_handler.py (quickstart).
 * A list's state comes from the backend (egeria_6_4_support.list_state):
 *   read, none (asked for, Egeria returned none), not-read (not asked for),
 *   needs-6.4 (platform before 6.4), not-known (platform version unreadable).
 * Absence is said in words; "needs Egeria 6.4" is never shown as an error or as "none".
 * The part between e64-shared:begin and e64-shared:end runs under node in
 * tests/test_e64_cards_js.py: keep it free of hooks. */
/* e64-shared:begin */
var E64_LIST_WORDS = {
  'none':     { text: 'None recorded.', tone: 'dim' },
  'not-read': { text: 'Not read: this list was not asked for.', tone: 'warn' },
  'not-known': { text: 'Not known: this platform’s Egeria version could not be read, so it may not have the Egeria 6.4 lists.', tone: 'warn' },
  'needs-6.4': { text: 'Needs Egeria 6.4.', tone: 'warn' },
};

// Words for a list that has no rows to show, or null when its rows should be shown.
function e64ListWords(st) {
  var s = st && st.state;
  if (s === 'read') return null;
  if (s === 'needs-6.4') return { text: (st.words || E64_LIST_WORDS['needs-6.4'].text), tone: 'warn' };
  return E64_LIST_WORDS[s] || E64_LIST_WORDS['not-read'];
}

function e64ParseTime(s) {
  if (s === null || s === undefined || s === '') return NaN;
  var t = Date.parse(String(s));
  return isNaN(t) ? NaN : t;
}

// UTC: Egeria dates are instants, usually at UTC midnight; local time would show the day before in the Americas.
function e64FmtDate(s) {
  var t = e64ParseTime(s);
  if (isNaN(t)) return s ? String(s) : '';
  return new Date(t).toLocaleDateString('en-GB', { year: 'numeric', month: 'short', day: 'numeric', timeZone: 'UTC' });
}

// One row per assessment, keyed by its relationship GUID. Rows group by r.guid: an element assessed
// more than once for a Decision, or a Decision an element was assessed for more than once. Each row
// of a group says which assessment it is ('2 of 3'), oldest first.
function decisionAssessmentRows(rows) {
  var list = (rows || []).slice();
  var byEl = {};
  list.forEach(function(r) { var k = r.guid || ''; (byEl[k] = byEl[k] || []).push(r); });
  Object.keys(byEl).forEach(function(k) {
    byEl[k].sort(function(a, b) {
      var ta = e64ParseTime(a.assessmentTime), tb = e64ParseTime(b.assessmentTime);
      if (isNaN(ta) && isNaN(tb)) return 0; if (isNaN(ta)) return 1; if (isNaN(tb)) return -1; return ta - tb;
    });
  });
  var out = [];
  Object.keys(byEl).sort(function(a, b) {
    var na = (byEl[a][0].displayName || a).toLowerCase(), nb = (byEl[b][0].displayName || b).toLowerCase();
    return na < nb ? -1 : na > nb ? 1 : 0;
  }).forEach(function(k) {
    var group = byEl[k];
    group.forEach(function(r, i) {
      out.push(Object.assign({}, r, {
        key: r.relationshipGuid || ('row-' + k + '-' + i),
        nth: group.length > 1 ? (i + 1) + ' of ' + group.length : '',
      }));
    });
  });
  return out;
}

var _E64_TONE = { ok: '#34d399', bad: '#f87171', warn: '#fbbf24', dim: 'var(--dim)' };

function E64ListNote({ st }) {
  var w = e64ListWords(st);
  if (!w) return null;
  return React.createElement('div', { className: 'e64-list-note', 'data-state': st && st.state,
    style: { fontSize: 12, color: _E64_TONE[w.tone] || 'var(--dim)', padding: '4px 0' } }, w.text);
}

function E64Needs64({ words }) {
  return React.createElement('div', { className: 'e64-needs64', role: 'status',
    style: { margin: 16, padding: '10px 14px', borderRadius: 6, border: '1px solid rgba(251,191,36,.4)', background: 'rgba(251,191,36,.08)', color: '#fbbf24', fontSize: 13, overflowWrap: 'anywhere' } },
    words || 'Needs Egeria 6.4.');
}

// The related element's name, linked when the page can open it: the page's own
// onNavigateToElement with its own predicate (E64UI.isLinkable; the Explorer sets
// _elementIsLinkable), or else the Portal-wide cross-app link (isElementLinkable /
// crossAppNavigate, from static/type-nav-map.json).
var E64UI = { isLinkable: null };

function _e64ElementCell(r, onNavigateToElement) {
  var go = null;
  if (r.guid && onNavigateToElement) {
    var pred = E64UI.isLinkable || (typeof isElementLinkable === 'function' ? isElementLinkable : null);
    if (pred && pred(r)) go = function() { onNavigateToElement(r); };
  } else if (r.guid && typeof isElementLinkable === 'function' && isElementLinkable(r)) {
    go = function() { crossAppNavigate(r); };
  }
  var name = r.displayName || r.qualifiedName || r.guid || '—';
  return React.createElement('div', null,
    go
      ? React.createElement('a', { href: '#', title: r.qualifiedName || r.guid, onClick: function(e) { e.preventDefault(); go(); } }, name)
      : React.createElement('span', { title: r.qualifiedName || r.guid }, name),
    r.typeName && React.createElement('div', { style: { fontSize: 10, color: 'var(--dim)' } }, r.typeName));
}

var _E64_TH = { textAlign: 'left', padding: '6px 8px', fontSize: 10, color: 'var(--dim)', fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.04em', borderBottom: '1px solid var(--border)', borderRight: '1px solid var(--border)', verticalAlign: 'bottom', whiteSpace: 'normal', overflowWrap: 'anywhere' };
var _E64_TD = { padding: '6px 8px', fontSize: 12, verticalAlign: 'top', whiteSpace: 'normal', wordBreak: 'break-word', overflowWrap: 'anywhere', borderTop: '1px solid var(--border)' };

// A plain <table>: egeria-resize.js makes every column draggable (owner rule: all widths user-resizable).
function E64Table({ cols, rows, cell, rowKey, minWidth }) {
  return React.createElement('div', { style: { overflowX: 'auto', maxWidth: '100%' } },
    React.createElement('table', { style: { width: '100%', minWidth: minWidth || 0, borderCollapse: 'collapse', tableLayout: 'fixed' } },
      React.createElement('colgroup', null, cols.map(function(c) { return React.createElement('col', { key: c[0], style: { width: c[2] } }); })),
      React.createElement('thead', null, React.createElement('tr', null,
        cols.map(function(c) { return React.createElement('th', { key: c[0], style: _E64_TH }, c[1]); }))),
      React.createElement('tbody', null, rows.map(function(r, i) {
        return React.createElement('tr', { key: rowKey(r, i), 'data-row-key': rowKey(r, i) },
          cols.map(function(c) { return React.createElement('td', { key: c[0], style: _E64_TD }, cell(c[0], r)); }));
      }))));
}

// Egeria's position is an Integer where 0 (or none) means unset (EmbeddedDataValueProperties,
// ProcessingVariableProperties, SupportedVariableTypeProperties); the backend sends position: null
// and positionSet: false for those.
function e64PositionText(r) {
  var n = r && r.position;
  return (r && r.positionSet && n !== null && n !== undefined) ? 'position ' + n : 'position unset';
}

// Set positions ascending, unset ones after them by name (the backend orders the same way).
function e64ByPosition(rows) {
  return (rows || []).slice().sort(function(a, b) {
    var sa = !!(a.positionSet && a.position !== null && a.position !== undefined);
    var sb = !!(b.positionSet && b.position !== null && b.position !== undefined);
    if (sa !== sb) return sa ? -1 : 1;
    if (sa && a.position !== b.position) return a.position - b.position;
    var na = (a.displayName || '').toLowerCase(), nb = (b.displayName || '').toLowerCase();
    return na < nb ? -1 : na > nb ? 1 : 0;
  });
}

var _E64_POSITIONED_COLS = [['element', 'Element', 220], ['position', 'Position', 110], ['label', 'Label', 140], ['description', 'Description', 240]];

// Used by / embedded / part of: one row per relationship, ordered by position, 'position unset' for 0.
function E64PositionedTable({ rows, st, onNavigateToElement, withPosition }) {
  var words = e64ListWords(st);
  var model = withPosition === false ? (rows || []) : e64ByPosition(rows);
  if (words && !model.length) return React.createElement(E64ListNote, { st: st });
  if (!model.length) return React.createElement(E64ListNote, { st: { state: 'none' } });
  var cols = withPosition === false ? _E64_POSITIONED_COLS.filter(function(c) { return c[0] !== 'position'; }) : _E64_POSITIONED_COLS;
  return React.createElement(E64Table, {
    cols: cols, rows: model, minWidth: 600,
    rowKey: function(r, i) { return r.relationshipGuid || ('row-' + i); },
    cell: function(k, r) {
      if (k === 'element') return _e64ElementCell(r, onNavigateToElement);
      if (k === 'position') return React.createElement('span', { style: { color: r.positionSet ? 'var(--text)' : 'var(--dim)' } }, e64PositionText(r));
      return r[k] || '';
    },
  });
}

// SupportedVariableType cardinality in words; an unset bound is said, not guessed.
function e64CardinalityText(r) {
  var b = function(v, w) { return (v === null || v === undefined || v === '') ? w + ' not set' : w + ' ' + v; };
  return b(r && r.minCardinality, 'min') + ', ' + b(r && r.maxCardinality, 'max');
}

// The columns each reverse-end list shows (e64_handler._REVERSE_SECTIONS sends the rows).
var _E64_RELATED_COLS = {
  associatedDecisions:     [['element', 'Decision', 200], ['label', 'Label', 140], ['importance', 'Importance', 110], ['disposition', 'Disposition', 120]],
  assessmentDecisions:     [['element', 'Decision', 200], ['assessment', 'Assessment', 160], ['when', 'Assessed', 110], ['assessor', 'Assessor', 150]],
  workedOnByProjects:      [['element', 'Project', 220], ['label', 'Label', 140], ['description', 'Description', 240]],
  projectTargets:          [['element', 'Target', 220], ['label', 'Label', 140], ['description', 'Description', 240]],
  processingVariables:     [['element', 'Configuration value', 220], ['position', 'Position', 110], ['label', 'Label', 140]],
  processVariableTypes:    [['element', 'Schema type', 220], ['position', 'Position', 110], ['cardinality', 'Cardinality', 170], ['label', 'Label', 140]],
  processVariableTypeUses: [['element', 'Used by', 220], ['position', 'Position', 110], ['cardinality', 'Cardinality', 170], ['label', 'Label', 140]],
  providesDataValues:      [['element', 'Configuration value', 220], ['label', 'Label', 140], ['description', 'Description', 240]],
};

// Rows in display order: assessments numbered per decision, positioned lists by position.
function e64RelatedRows(list) {
  var rows = (list && list.rows) || [];
  if (list && list.key === 'assessmentDecisions') return decisionAssessmentRows(rows);
  if (list && (_E64_RELATED_COLS[list.key] || []).some(function(c) { return c[0] === 'position'; })) return e64ByPosition(rows);
  return rows;
}

// "a", "a or b", "a, b or c": the words for "none of these" (PO-73).
function e64JoinOr(words) {
  if (words.length < 2) return words.join('');
  return words.slice(0, -1).join(', ') + ' or ' + words[words.length - 1];
}

// True when every list was read and is empty: the panel then says so in one line.
function e64RelatedAllNone(data) {
  var lists = [];
  ((data && data.sections) || []).forEach(function(s) { lists = lists.concat(s.lists || []); });
  return lists.length > 0 && lists.every(function(l) { return l.st && l.st.state === 'none' && !(l.rows || []).length; });
}

function E64BranchBadge({ branch, carries }) {
  if (!branch) {
    if (carries === null || carries === undefined) return React.createElement('span', { className: 'badge e64-branch', 'data-state': 'not-known',
      style: { color: '#fbbf24', border: '0.5px solid rgba(251,191,36,.4)', background: 'transparent' } }, 'Branch: not known');
    return null;
  }
  var label = '⎇ Branch' + (branch.displayName ? ': ' + branch.displayName : '');
  var detail = [branch.purpose, branch.scope].filter(Boolean).join(' · ');
  return React.createElement('span', { className: 'badge e64-branch', 'data-state': 'branch', title: [detail, branch.url].filter(Boolean).join('\n'),
    style: { color: '#f0abfc', border: '0.5px solid rgba(240,171,252,.5)', background: 'rgba(240,171,252,.08)', whiteSpace: 'normal', overflowWrap: 'anywhere' } },
    label, detail && React.createElement('span', { style: { color: 'var(--dim)' } }, ' — ' + detail),
    branch.url && React.createElement('a', { href: branch.url, target: '_blank', rel: 'noopener noreferrer', style: { marginLeft: 6 } }, '↗'));
}

// The hook-free body of E64RelatedPanel, given the /api/e64/elements/{guid}/related answer.
function E64RelatedRows({ data, onNavigateToElement }) {
  if (!data) return null;
  if (data.needs64) return React.createElement(E64Needs64, { words: data.words });
  var hdr = { fontWeight: 600, fontSize: 12, margin: '12px 0 4px', color: 'var(--text)' };
  var badge = React.createElement(E64BranchBadge, { branch: data.branch, carries: data.carries });
  if (e64RelatedAllNone(data)) return React.createElement('div', null, badge,
    React.createElement('div', { className: 'e64-list-note', 'data-state': 'all-none', style: { fontSize: 12, color: 'var(--dim)', padding: '4px 0' } },
      'None recorded: no ' + e64JoinOr((data.sections || []).map(function(s) { return s.title.toLowerCase(); })) + ' are linked to this element.'));
  return React.createElement('div', null, badge,
    (data.sections || []).map(function(sec) {
      return React.createElement('div', { key: sec.key, 'data-section': sec.key },
        (sec.lists || []).map(function(l) {
          var rows = e64RelatedRows(l);
          var cols = _E64_RELATED_COLS[l.key] || [['element', 'Element', 220], ['label', 'Label', 140]];
          return React.createElement('div', { key: l.key, 'data-list': l.key },
            React.createElement('div', { style: hdr }, l.label + (l.st && l.st.state === 'read' ? ' (' + rows.length + ')' : '')),
            !rows.length ? React.createElement(E64ListNote, { st: (l.st && l.st.state === 'read') ? { state: 'none' } : l.st })
              : React.createElement(E64Table, {
                  cols: cols, rows: rows, minWidth: cols.reduce(function(n, c) { return n + c[2]; }, 0),
                  rowKey: function(r, i) { return r.key || r.relationshipGuid || ('row-' + i); },
                  cell: function(k, r) {
                    if (k === 'element') return _e64ElementCell(r, onNavigateToElement);
                    if (k === 'position') return React.createElement('span', { style: { color: r.positionSet ? 'var(--text)' : 'var(--dim)' } }, e64PositionText(r));
                    if (k === 'cardinality') return e64CardinalityText(r);
                    if (k === 'when') return r.assessmentTime ? e64FmtDate(r.assessmentTime) : 'not recorded';
                    if (k === 'assessment') return React.createElement('div', null, r.label || '—',
                      r.nth && React.createElement('div', { style: { fontSize: 10, color: 'var(--dim)' } }, 'assessment ' + r.nth + ' for this decision'));
                    if (k === 'assessor') return [r.assessor, r.assessorTypeName].filter(Boolean).join(' · ') || '—';
                    return r[k] || '';
                  },
                }));
        }));
    }));
}
/* e64-shared:end */

// The 6.4 rows on an element's existing card: fetched when the card opens (a small read,
// limited to the 6.4 relationship types). The page passes its own onNavigateToElement, or
// rows link across apps.
function E64RelatedPanel({ guid, creds, onNavigateToElement }) {
  var ctxCreds = React.useContext(CredContext);   // the page's credentials (both SPAs provide CredContext)
  creds = creds || ctxCreds;
  const [st, setSt] = React.useState({ state: 'loading', data: null, error: '' });
  React.useEffect(function() {
    if (!guid) return;
    var cancelled = false;
    setSt({ state: 'loading', data: null, error: '' });
    egeriaFetch('/api/e64/elements/' + encodeURIComponent(guid) + '/related', creds)
      .then(function(r) { return r.json().catch(function() { return {}; }).then(function(b) { if (!r.ok) throw new Error(b.detail || ('HTTP ' + r.status)); return b; }); })
      .then(function(d) { if (!cancelled) setSt({ state: 'ready', data: d, error: '' }); })
      .catch(function(e) { if (!cancelled) setSt({ state: 'error', data: null, error: e.message }); });
    return function() { cancelled = true; };
  }, [guid, creds]);
  var sectionHdr = { fontWeight: 700, fontSize: 13, marginBottom: 6, marginTop: 20, paddingBottom: 6, borderBottom: '1px solid var(--border)', color: 'var(--accent)' };
  return React.createElement('div', { className: 'e64-related' },
    React.createElement('div', { style: sectionHdr }, 'Decisions, projects and configuration values'),
    st.state === 'loading' ? React.createElement('div', { style: { fontSize: 12, color: 'var(--dim)' } }, 'Loading…')
    : st.state === 'error' ? React.createElement('div', { style: { fontSize: 12, color: '#f87171' } }, 'Couldn’t read the Egeria 6.4 links: ' + st.error)
    : React.createElement(E64RelatedRows, { data: st.data, onNavigateToElement: onNavigateToElement }));
}

// A JSON read that keeps the HTTP status on the error (404 = not found, said as such).
function _e64FetchJson(url, creds) {
  return egeriaFetch(url, creds).then(function(r) {
    if (r.ok) return r.json();
    return r.json().catch(function() { return {}; }).then(function(body) {
      var err = new Error((body && body.detail) || ('HTTP ' + r.status));
      err.status = r.status;
      throw err;
    });
  });
}

// A list + detail pane for one element type: the Explorer's Decisions, The Catalog's Configuration
// Values and Models and Runs. The open item is published for the Promise/Memento toggle
// (window.__egeriaNavExtra, the same way as the Explorer's own nav hook).
// cfg: { listUrl, detailUrl(guid), noun, nounPlural, empty, Detail, sideKey, subtitle(item) }
function E64ElementsView({ cfg, navGuid, onNavigateToElement }) {
  const creds = React.useContext(CredContext);
  const [sideW, onDivDown] = useResizable(280, null, null, cfg.sideKey);
  const [filter, setFilter] = React.useState('');
  const [inclTempl, setInclTempl] = React.useState(false);
  const [attempt, setAttempt] = React.useState(0);
  const [list, setList] = React.useState({ state: 'loading', items: [], capped: false, error: '', words: '' });
  const [selected, setSelected] = React.useState(function() {
    return new URLSearchParams(window.location.search).get('guid') || null;
  });
  React.useEffect(function() {
    window.__egeriaNavExtra = { guid: selected || null, kind: null };
    return function() { window.__egeriaNavExtra = null; };
  }, [selected || '']);
  const [detail, setDetail] = React.useState({ state: 'idle', data: null, error: '', status: 0 });

  React.useEffect(function() {
    if (!creds) return;
    setList({ state: 'loading', items: [], capped: false, error: '', words: '' });
    _e64FetchJson(cfg.listUrl + (inclTempl ? '?include_templates=true' : ''), creds)
      .then(function(d) {
        if (d.needs64 || d.needsVersion) setList({ state: 'needs64', items: [], capped: false, error: '', words: d.words });
        else setList({ state: 'ready', items: d.items || [], capped: !!d.capped, error: '', words: '' });
      })
      .catch(function(e) { setList({ state: 'error', items: [], capped: false, error: e.message, words: '' }); });
  }, [creds, attempt, inclTempl]);

  React.useEffect(function() { if (navGuid) setSelected(navGuid); }, [navGuid]);

  React.useEffect(function() {
    if (!selected || !creds) { setDetail({ state: 'idle', data: null, error: '', status: 0 }); return; }
    var cancelled = false;
    setDetail({ state: 'loading', data: null, error: '', status: 0 });
    _e64FetchJson(cfg.detailUrl(selected), creds)
      .then(function(d) { if (!cancelled) setDetail(d.needs64 ? { state: 'needs64', data: null, error: d.words, status: 200 } : { state: 'ready', data: d, error: '', status: 200 }); })
      .catch(function(e) { if (!cancelled) setDetail({ state: e.status === 404 ? 'missing' : 'error', data: null, error: e.message, status: e.status || 0 }); });
    return function() { cancelled = true; };
  }, [selected, creds, attempt]);

  var filtered = React.useMemo(function() {
    var q = filter.trim().toLowerCase();
    if (!q) return list.items;
    return list.items.filter(function(s) {
      return [s.displayName, s.qualifiedName, cfg.subtitle(s)].some(function(v) { return (v || '').toLowerCase().includes(q); });
    });
  }, [list.items, filter]);

  var msg = function(text, color) { return React.createElement('div', { style: { padding: 12, color: color || 'var(--dim)', fontSize: 12, overflowWrap: 'anywhere' } }, text); };

  return React.createElement('div', { className: 'body' },
    React.createElement('div', { className: 'sidebar', style: { width: sideW, display: 'flex', flexDirection: 'column' } },
      React.createElement('div', { className: 'search-wrap', style: { display: 'flex', flexDirection: 'column', gap: 6 } },
        React.createElement('input', { className: 'search-input', type: 'search', placeholder: 'Filter ' + cfg.nounPlural.toLowerCase() + '…', value: filter, onChange: function(e) { setFilter(e.target.value); } }),
        React.createElement('div', { style: { display: 'flex', alignItems: 'center', gap: 8 } },
          React.createElement('label', { style: { display: 'flex', alignItems: 'center', gap: 5, fontSize: 11, color: 'var(--dim)', cursor: 'pointer', userSelect: 'none' } },
            React.createElement('input', { type: 'checkbox', checked: inclTempl, onChange: function(e) { setInclTempl(e.target.checked); }, style: { margin: 0, cursor: 'pointer', accentColor: 'var(--accent)' } }),
            'Include templates'),
          React.createElement('button', {
            onClick: function() { setAttempt(function(a) { return a + 1; }); },
            style: { marginLeft: 'auto', padding: '3px 10px', borderRadius: 4, border: '1px solid var(--border)', background: 'rgba(20,32,52,.8)', color: 'var(--text)', cursor: 'pointer', fontSize: 11 },
          }, '↻ Refresh'))),
      list.state === 'loading' && msg('Loading…'),
      list.state === 'needs64' && React.createElement(E64Needs64, { words: list.words }),
      list.state === 'error' && msg('Couldn\'t read ' + cfg.nounPlural.toLowerCase() + ': ' + list.error, '#f87171'),
      list.state === 'ready' && list.items.length === 0 && msg(cfg.empty),
      list.state === 'ready' && list.items.length > 0 && filtered.length === 0 && msg('No matches.'),
      list.state === 'ready' && list.capped && msg('Showing the first ' + list.items.length + ' — the list may be incomplete.', '#fbbf24'),
      React.createElement('div', { style: { overflowY: 'auto', flex: 1 } },
        filtered.map(function(s) {
          var on = s.guid === selected;
          var sub = cfg.subtitle(s);
          return React.createElement('div', { key: s.guid, className: 'tree-item' + (on ? ' sel' : ''), onClick: function() { setSelected(s.guid); },
            style: { display: 'block', minWidth: 0, padding: '6px 10px', whiteSpace: 'normal', overflowWrap: 'anywhere' } },
            React.createElement('div', { style: { fontWeight: on ? 600 : 400, fontSize: 13 } }, s.displayName || s.qualifiedName || s.guid),
            sub && React.createElement('div', { title: sub, style: { fontSize: 11, color: 'var(--dim)', marginTop: 2 } }, sub));
        }))),
    React.createElement(ResizeDivider, { onMouseDown: onDivDown }),
    React.createElement('div', { className: 'main', style: { minWidth: 0 } },
      !selected ? (list.state === 'needs64' ? React.createElement(E64Needs64, { words: list.words }) : msg('Select a ' + cfg.noun.toLowerCase() + ' to see it.'))
      : detail.state === 'loading' ? msg('Loading…')
      : detail.state === 'needs64' ? React.createElement(E64Needs64, { words: detail.error })
      : detail.state === 'missing' ? msg(cfg.noun + ' ' + selected + ' was not found: ' + detail.error, '#fbbf24')
      : detail.state === 'error' ? msg('Couldn\'t read this ' + cfg.noun.toLowerCase() + ' (' + (detail.status ? 'HTTP ' + detail.status + ': ' : '') + detail.error + ').', '#f87171')
      : detail.data && React.createElement(cfg.Detail, { key: detail.data.guid, detail: detail.data, onNavigateToElement: onNavigateToElement })
    )
  );
}

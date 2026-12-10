/* egeria-diagrams.js — the one function the Portal draws Mermaid diagrams with.
 * SPDX-License-Identifier: Apache-2.0
 * Copyright Contributors to the ODPi Egeria project.
 *
 *   EgeriaDiagrams.render(source, {theme: 'default' | 'dark'}) -> Promise<{svg, via, note}>
 *
 * The Portal Admin setting (GET /api/platform/diagram-renderer) says how: "pele" (the default) draws in the browser with
 * Pele (/vendor/pele@1.13.0) and asks Kroki, the self-hosted diagram service, for any diagram Pele cannot draw; "kroki"
 * always asks Kroki. Browser mermaid.js is never the backup. `via` says which drew it, and `note` is a quiet sentence
 * when the backup did, for the page to show beside the diagram. A diagram that neither can draw rejects with the reasons,
 * never a placeholder picture.
 *
 * Pele's answer goes to Kroki when it throws, comes back empty, is a placeholder ("Maximum text size", "Syntax error"),
 * or draws no text for a source that has nodes. Every SVG, Pele's or Kroki's, is passed through DOMPurify before it is
 * returned. Egeria's names are escaped for each renderer before it reads them (escapePeleLabels, escapeShapeLabels).
 *
 * Plain JS with no DOM or React at load, so the non-React pages use it too, and it is tested under node
 * (tests/test_egeria_diagrams_js.py). The same file is in quickstart and freshstart (shared-portal-files.txt).
 */
(function (root, factory) {
  var api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.EgeriaDiagrams = api;
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var PELE_SRC = '/vendor/pele@1.13.0/pele.min.js';
  // Sources over Pele's 50,000-character default (the Digital Product Catalog is 135,000) still draw, in tens of ms.
  var PELE_LIMITS = { limit: 1000000, maxEdges: 5000, outputLimit: 50000000 };
  var PLACEHOLDER = /Maximum Text size|Edge limit exceeded|Syntax error in (?:text|graph)|Parse error on line/i;
  var DARK_CSS = '.egeria-diagram-dark{--pele-bg:#1a1d27;--pele-fg:#e2e4f0;--pele-line:#8b93ad;--pele-border:#3b4160;' +
    '--pele-surface:#242838;--pele-surface-alt:#2d3247;--pele-muted:#a3abc0}' +
    '.egeria-diagram-kroki-light{background:#fff;border-radius:4px;padding:4px}' +
    '.egeria-diagram-note{font-size:11px;opacity:.7;margin:2px 0 0}';

  // Mermaid reads a node's @{ shape: …, label: "…" } block as YAML and then as markdown, and Egeria writes names into that
  // label as text: "*Type*\n**name**", sometimes followed by "\nproperty: value" lines. Since odpi/egeria#9500 it writes
  // a backslash as the entity code #92; (and a backtick as #96;); an older Egeria writes the backslash itself. Unescaped,
  // a raw backslash (a directory layout pattern such as run_{n:\d+}) is an unknown YAML escape and the whole diagram fails;
  // markdown drops the * of *.log, takes the underscores of __init__.py as bold, and <id> vanishes as a tag.
  // Pele and mermaid.js need different escapes, so each renderer gets its own; both keep Egeria's #code; entities.
  var LABEL_BLOCK = /(@\{[^"\n]*\blabel:\s*")([\s\S]*?)("\s*\})/g;
  var NAME_CHARS = /[\\*_]|<(?!br\s*\/?>)/g;

  /** {head: '*Type*\n**', name, tail: '\nproperty: value…'} for Egeria's label form, or null for any other text. */
  function splitLabel(text) {
    var m = /^(\*[^\n*]*\*\s*\*\*)([^\n]*)\*\*(\n[\s\S]*)?$/.exec(text);   // the type and name: a newline or a space apart
    return m ? { head: m[1], name: m[2], tail: m[3] || '' } : null;
  }

  // Pele reads YAML, then markdown with no backslash escapes, and turns #code; into the character after its markdown.
  // So each character it would act on is written as its own entity code; checked against the vendored Pele 1.13.0.
  function escapePeleLabels(code) {
    var entity = function (c) { return '#' + c.charCodeAt(0) + ';'; };
    return String(code).replace(LABEL_BLOCK, function (_, open, text, close) {
      var p = splitLabel(text);
      if (!p) return open + text + close;   // not Egeria's name form: Pele reads it as written (YAML escapes included)
      return open + p.head + p.name.replace(NAME_CHARS, entity) + '**' + p.tail.replace(NAME_CHARS, entity) + close;
    });
  }

  // mermaid.js (Kroki) turns #code; into the character BEFORE its markdown, so Egeria's #92; would then escape the next
  // character (\. draws as "."). Turn it back into a backslash and escape for YAML (halves backslashes) then markdown
  // (halves them again, and \* \_ keep * and _): a backslash takes four. Checked with mermaid 11 through Kroki.
  function escapeShapeLabels(code) {
    var slashes = function (s) { return s.replace(/\\/g, '\\\\\\\\'); };
    var name = function (s) {
      return s.replace(NAME_CHARS, function (c) { return c === '\\' ? '\\\\\\\\' : c === '<' ? '&lt;' : '\\\\' + c; });
    };
    return String(code).replace(LABEL_BLOCK, function (_, open, text, close) {
      text = text.replace(/#92;/g, '\\');
      var p = splitLabel(text);
      if (!p) return open + slashes(text) + close;
      return open + slashes(p.head) + name(p.name) + '**' + name(p.tail) + close;
    });
  }

  function svgText(svg) {   // the words in an SVG, without its <style> block
    return String(svg).replace(/<style[\s\S]*?<\/style>/gi, ' ').replace(/<[^>]*>/g, ' ');
  }

  function bodyOf(source) {   // the diagram text after front matter and directives
    return String(source).replace(/^\s*---[\s\S]*?\n---\s*\n/, '').replace(/%%\{[\s\S]*?\}%%/g, '').trim();
  }

  /** Why an SVG should not be trusted as the diagram (a sentence), or '' when it is fine. */
  function problemWith(svg, source) {
    if (!svg || typeof svg !== 'string' || svg.indexOf('<svg') < 0) return 'it returned no picture';
    if (PLACEHOLDER.test(svgText(svg))) return 'it returned a placeholder, not the diagram';
    var body = bodyOf(source);
    var hasNodes = /^(?:flowchart|graph)\b/i.test(body) && /\S+\s*(?:@\{|\[|\(|\{|-->|---|-\.|==>)/.test(body.split('\n').slice(1).join('\n'));
    if (hasNodes && !/<text\b|<foreignObject\b/i.test(svg)) return 'it drew no labels for a diagram that has nodes';
    return '';
  }

  function create(deps) {
    var settingPromise = null;

    function setting() {
      if (!settingPromise) {
        settingPromise = Promise.resolve().then(function () { return deps.setting(); })
          .then(function (v) { return v === 'kroki' ? 'kroki' : 'pele'; })
          .catch(function () { return 'pele'; });   // an unreadable setting is the default, never a blocker
      }
      return settingPromise;
    }

    function viaPele(source) {
      return Promise.resolve().then(function () { return deps.loadPele(); }).then(function (pele) {
        var out = pele.render(escapePeleLabels(source), PELE_LIMITS);
        var svg = out && out.svg;
        var bad = problemWith(svg, source);
        if (bad) throw new Error(bad);
        return svg;
      });
    }

    function viaKroki(source) {
      return Promise.resolve().then(function () { return deps.kroki(escapeShapeLabels(source)); }).then(function (svg) {
        var bad = problemWith(svg, source);
        if (bad) throw new Error(bad);
        return svg;
      });
    }

    function render(source, opts) {
      opts = opts || {};
      var dark = opts.theme === 'dark';
      var finish = function (svg, via, note) {
        return { svg: deps.sanitize(svg), via: via, note: note || '', dark: dark, light: via === 'kroki' && dark };
      };
      return setting().then(function (mode) {
        if (mode === 'kroki') {
          return viaKroki(source).then(function (svg) { return finish(svg, 'kroki', ''); }, function (e) {
            throw new Error('The diagram service (Kroki) could not draw this diagram: ' + e.message);
          });
        }
        return viaPele(source).then(function (svg) { return finish(svg, 'pele', ''); }, function (peleErr) {
          return viaKroki(source).then(function (svg) {
            return finish(svg, 'kroki', 'Drawn by the backup renderer (Kroki): Pele could not draw it (' + peleErr.message + ').');
          }, function (krokiErr) {
            throw new Error('This diagram could not be drawn. Pele: ' + peleErr.message + '. Kroki: ' + krokiErr.message + '.');
          });
        });
      });
    }

    return { render: render, setting: setting };
  }

  // ── the browser's own dependencies ──────────────────────────────────────────────────────────────────────────────────
  function browserDeps() {
    var pelePromise = null;
    return {
      setting: function () {
        return fetch('/api/platform/diagram-renderer').then(function (r) { return r.ok ? r.json() : {}; })
          .then(function (d) { return d && d.renderer; });
      },
      loadPele: function () {
        if (typeof pele !== 'undefined' && pele.render) return Promise.resolve(pele);
        if (!pelePromise) {
          pelePromise = new Promise(function (resolve, reject) {
            var s = document.createElement('script');
            s.src = PELE_SRC;
            s.onload = function () { typeof pele !== 'undefined' && pele.render ? resolve(pele) : reject(new Error('the Pele script loaded without a renderer')); };
            s.onerror = function () { reject(new Error('the Pele script did not load')); };
            document.head.appendChild(s);
          }).catch(function (e) { pelePromise = null; throw e; });
        }
        return pelePromise;
      },
      kroki: function (source) {
        return fetch('/api/diagrams/mermaid', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ source: source })
        }).then(function (r) {
          return r.json().catch(function () { return {}; }).then(function (b) {
            if (!r.ok) throw new Error(b.detail || b.error || ('HTTP ' + r.status));   // slowapi's 429 says "error"
            return b.svg;
          });
        });
      },
      sanitize: function (svg) {
        // DOMPurify (portal-vendor/dompurify@3) is required: an SVG is never inserted unsanitised.
        if (typeof DOMPurify === 'undefined') throw new Error('DOMPurify is not loaded, so the diagram was not inserted');
        // mermaid.js (Kroki's engine) writes labels as HTML inside <foreignObject> unless the source turns that off, so the
        // HTML profile and foreignObject are allowed; DOMPurify still removes scripts, event handlers and javascript: links.
        return DOMPurify.sanitize(svg, {
          USE_PROFILES: { svg: true, svgFilters: true, html: true }, ADD_TAGS: ['foreignObject'], ADD_ATTR: ['target'],
          HTML_INTEGRATION_POINTS: { foreignobject: true },           // lets the labels' HTML stay inside foreignObject
          FORBID_TAGS: ['img', 'iframe', 'object', 'embed', 'form', 'input', 'button', 'video', 'audio']
        });
      }
    };
  }

  function installCss() {
    if (typeof document === 'undefined' || document.getElementById('egeria-diagrams-css')) return;
    var st = document.createElement('style');
    st.id = 'egeria-diagrams-css';
    st.textContent = DARK_CSS;
    document.head.appendChild(st);
  }

  /** Draw `source` into `el` (an element): the SVG, then a quiet note when the backup drew it. Resolves to the result; on
   *  failure shows the reasons in `el` and rejects. `opts.theme` 'dark' for the dark pages. */
  function renderInto(el, source, opts) {
    installCss();
    var dark = opts && opts.theme === 'dark';
    return api.render(source, opts).then(function (res) {
      el.classList.toggle('egeria-diagram-dark', dark && res.via === 'pele');
      el.classList.toggle('egeria-diagram-kroki-light', res.light);
      el.innerHTML = res.svg;
      if (res.note) {
        var p = document.createElement('p');
        p.className = 'egeria-diagram-note';
        p.textContent = res.note;
        el.appendChild(p);
      }
      return res;
    }, function (err) {
      el.textContent = '';
      var pre = document.createElement('pre');
      pre.style.cssText = 'color:#c53030;font-size:11px;white-space:pre-wrap';
      pre.textContent = String(err && err.message || err);
      el.appendChild(pre);
      throw err;
    });
  }

  var api = {
    create: create, escapePeleLabels: escapePeleLabels, escapeShapeLabels: escapeShapeLabels, problemWith: problemWith,
    renderInto: renderInto,
    PELE_LIMITS: PELE_LIMITS, PELE_SRC: PELE_SRC,
    render: function (source, opts) {
      api._default = api._default || create(browserDeps());
      return api._default.render(source, opts);
    }
  };
  return api;
});

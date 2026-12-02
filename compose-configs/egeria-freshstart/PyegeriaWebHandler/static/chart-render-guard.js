/* SPDX-License-Identifier: Apache-2.0
 * Copyright Contributors to the ODPi Egeria project.
 *
 * chart-render-guard.js — one shared function every page that embeds a Vega-Lite chart spec
 * calls before handing it to vegaEmbed. Chart specs are validated against a list of allowed
 * features before they are drawn: this is an allow-list, not a deny-list, so an unrecognised
 * shape is refused rather than passed through. Loaded via <script> AFTER vega/vega-lite/vega-embed
 * and BEFORE each page's own script, so renderChartSpec is a plain global referenced by name.
 *
 * validateChartSpec(spec) returns { ok: true } or { ok: false, reason: "<short, generic reason>" }.
 * The reason never echoes any part of the spec, so a rejection message is safe to show or log.
 *
 * renderChartSpec(container, spec, embedOptions) validates first; on failure it shows
 * "this chart was not drawn: <reason>" in `container` and returns null without ever calling
 * vegaEmbed on the unvalidated spec. On success it calls vegaEmbed exactly as the caller would
 * have, and returns the vegaEmbed() promise.
 */
(function () {
  "use strict";

  // ---- allow-lists -----------------------------------------------------------------------
  // Every entry below was checked against the real chart specs pyegeria 6.3.6's chart
  // generators (vega_utilities.py) and report-spec formatter (format_set_executor.py) produce,
  // plus this repo's own fixtures. Extend only after re-checking against the generators of
  // whatever pyegeria version is current; do not add a feature because it is ordinary
  // Vega-Lite syntax — only because a real, read generator emits it.
  var TOP_LEVEL_KEYS = ["$schema", "title", "description", "data", "mark", "encoding", "transform", "layer"];
  var MARK_TYPES = ["bar", "arc", "area", "line", "point", "text"];
  var MARK_PROPS = ["type", "tooltip", "innerRadius", "filled", "opacity", "point", "dy"];
  var ENCODING_CHANNELS = ["x", "y", "color", "theta", "text", "tooltip"];
  var ENCODING_PROPS = ["field", "type", "title", "sort", "legend", "axis", "stack"];
  var AXIS_PROPS = ["labelAngle"];
  var FIELD_TYPES = ["nominal", "quantitative", "temporal", "ordinal"];
  var TRANSFORM_SHAPES = ["fold", "filter"]; // a transform step is exactly one of these two shapes

  function isPlainObject(v) { return v !== null && typeof v === "object" && !Array.isArray(v); }
  function isPlainString(v) { return typeof v === "string"; }
  function isPrimitive(v) { return v === null || typeof v === "string" || typeof v === "number" || typeof v === "boolean"; }

  // ---- the filter-expression grammar -----------------------------------------------------
  // Allowed: datum.<identifier>(.<identifier>)*, an optional unary "!", an optional comparison
  // against a literal (number / quoted string / true / false / null), chained with && or ||.
  // No function calls, no bracket access, no identifier other than "datum" and its dotted path.
  var IDENT = "[A-Za-z_][A-Za-z0-9_]*";
  var DATUM_PATH = new RegExp("^datum(\\." + IDENT + ")+$");
  var LITERAL = new RegExp("^(-?[0-9]+(\\.[0-9]+)?|'[^'\\\\]*'|\"[^\"\\\\]*\"|true|false|null)$");
  var COMPARISON_OPS = ["==", "!=", "<=", ">=", "<", ">"];

  function isAllowedComparand(s) {
    s = s.trim();
    return DATUM_PATH.test(s) || LITERAL.test(s);
  }

  function isAllowedTerm(term) {
    term = term.trim();
    if (term.indexOf("(") !== -1 || term.indexOf("[") !== -1) return false; // no calls, no bracket access
    var negated = term[0] === "!";
    var rest = negated ? term.slice(1).trim() : term;
    for (var i = 0; i < COMPARISON_OPS.length; i++) {
      var op = COMPARISON_OPS[i];
      var at = rest.indexOf(op);
      if (at !== -1) {
        var left = rest.slice(0, at), right = rest.slice(at + op.length);
        return isAllowedComparand(left) && isAllowedComparand(right) && left.indexOf("(") === -1 && left.indexOf("[") === -1 && right.indexOf("(") === -1 && right.indexOf("[") === -1;
      }
    }
    return DATUM_PATH.test(rest);
  }

  function isAllowedFilterExpr(expr) {
    if (typeof expr !== "string" || !expr) return false;
    if (expr.indexOf("(") !== -1 || expr.indexOf("[") !== -1) return false; // no calls, no bracket access, up front
    var terms = expr.split(/&&|\|\|/);
    for (var i = 0; i < terms.length; i++) {
      if (!isAllowedTerm(terms[i])) return false;
    }
    return true;
  }

  // ---- the walk ----------------------------------------------------------------------------
  function fail(reason) { return { ok: false, reason: reason }; }
  var OK = { ok: true };

  function checkKeys(obj, allowed, where) {
    for (var k in obj) {
      if (Object.prototype.hasOwnProperty.call(obj, k) && allowed.indexOf(k) === -1) return fail(where + ": an unrecognised field");
    }
    return OK;
  }

  function checkEncodingDef(def) {
    if (!isPlainObject(def)) return fail("an encoding channel has an unrecognised shape");
    var r = checkKeys(def, ENCODING_PROPS, "an encoding channel");
    if (!r.ok) return r;
    if ("field" in def && !isPlainString(def.field)) return fail("an encoding field is not a plain name");
    if ("type" in def && FIELD_TYPES.indexOf(def.type) === -1) return fail("an encoding type is not recognised");
    if ("title" in def && !isPrimitive(def.title)) return fail("an encoding title is not plain text");
    if ("sort" in def) {
      var s = def.sort;
      var sortOk = s === null || isPlainString(s) || (Array.isArray(s) && s.every(isPlainString));
      if (!sortOk) return fail("an encoding sort value has an unrecognised shape");
    }
    if ("legend" in def && def.legend !== null && !isPlainObject(def.legend)) return fail("an encoding legend has an unrecognised shape");
    if ("legend" in def && isPlainObject(def.legend)) { var lr = checkKeys(def.legend, [], "a legend"); if (!lr.ok) return lr; }
    if ("axis" in def) {
      if (!isPlainObject(def.axis)) return fail("an encoding axis has an unrecognised shape");
      var ar = checkKeys(def.axis, AXIS_PROPS, "an encoding axis");
      if (!ar.ok) return ar;
      if ("labelAngle" in def.axis && typeof def.axis.labelAngle !== "number") return fail("an axis labelAngle is not a number");
    }
    if ("stack" in def && def.stack !== null && def.stack !== false) return fail("an encoding stack value has an unrecognised shape");
    return OK;
  }

  function checkEncoding(enc) {
    if (!isPlainObject(enc)) return fail("the encoding has an unrecognised shape");
    for (var channel in enc) {
      if (!Object.prototype.hasOwnProperty.call(enc, channel)) continue;
      if (ENCODING_CHANNELS.indexOf(channel) === -1) return fail("an unrecognised encoding channel");
      var v = enc[channel];
      if (Array.isArray(v)) {
        for (var i = 0; i < v.length; i++) { var r = checkEncodingDef(v[i]); if (!r.ok) return r; }
      } else {
        var r2 = checkEncodingDef(v); if (!r2.ok) return r2;
      }
    }
    return OK;
  }

  function checkMark(mark) {
    if (isPlainString(mark)) return MARK_TYPES.indexOf(mark) === -1 ? fail("an unrecognised chart type") : OK;
    if (!isPlainObject(mark)) return fail("the chart type has an unrecognised shape");
    if (MARK_TYPES.indexOf(mark.type) === -1) return fail("an unrecognised chart type");
    var r = checkKeys(mark, MARK_PROPS, "a chart type");
    if (!r.ok) return r;
    for (var k in mark) {
      if (Object.prototype.hasOwnProperty.call(mark, k) && k !== "type" && !isPrimitive(mark[k])) return fail("a chart type option is not a plain value");
    }
    return OK;
  }

  function checkTransformStep(step) {
    if (!isPlainObject(step)) return fail("a transform step has an unrecognised shape");
    var keys = Object.keys(step);
    if (keys.length === 1 && keys[0] === "filter") {
      return isAllowedFilterExpr(step.filter) ? OK : fail("a transform filter expression is not recognised");
    }
    if ("fold" in step) {
      var r = checkKeys(step, ["fold", "as"], "a transform step");
      if (!r.ok) return r;
      if (!Array.isArray(step.fold) || !step.fold.every(isPlainString)) return fail("a transform fold list has an unrecognised shape");
      if ("as" in step && (!Array.isArray(step.as) || !step.as.every(isPlainString))) return fail("a transform fold alias has an unrecognised shape");
      return OK;
    }
    return fail("an unrecognised transform step");
  }

  function checkTransform(t) {
    if (!Array.isArray(t)) return fail("the transform list has an unrecognised shape");
    for (var i = 0; i < t.length; i++) { var r = checkTransformStep(t[i]); if (!r.ok) return r; }
    return OK;
  }

  function checkData(data) {
    if (!isPlainObject(data)) return fail("the chart data has an unrecognised shape");
    var r = checkKeys(data, ["values"], "the chart data");
    if (!r.ok) return r;
    if (!Array.isArray(data.values)) return fail("the chart data is not a plain list of rows");
    for (var i = 0; i < data.values.length; i++) {
      if (!isPlainObject(data.values[i])) return fail("a chart data row has an unrecognised shape");
    }
    return OK;
  }

  function checkLayerEntry(entry) {
    if (!isPlainObject(entry)) return fail("a chart layer has an unrecognised shape");
    var r = checkKeys(entry, ["mark", "encoding", "transform"], "a chart layer");
    if (!r.ok) return r;
    if ("mark" in entry) { var m = checkMark(entry.mark); if (!m.ok) return m; }
    if ("encoding" in entry) { var e = checkEncoding(entry.encoding); if (!e.ok) return e; }
    if ("transform" in entry) { var t = checkTransform(entry.transform); if (!t.ok) return t; }
    return OK;
  }

  /** Walk a parsed (already-JSON.parse'd, not a string) Vega-Lite object. Never throws. */
  function validateChartSpec(spec) {
    if (!isPlainObject(spec)) return fail("the chart specification has an unrecognised shape");
    var top = checkKeys(spec, TOP_LEVEL_KEYS, "the chart specification");
    if (!top.ok) return top;
    if (typeof spec.$schema !== "string" || spec.$schema.indexOf("vega-lite") === -1) return fail("the chart schema is not recognised");
    if ("title" in spec && !isPrimitive(spec.title)) return fail("the chart title is not plain text");
    if ("description" in spec && !isPrimitive(spec.description)) return fail("the chart description is not plain text");
    if ("data" in spec) { var d = checkData(spec.data); if (!d.ok) return d; }
    if ("mark" in spec) { var m = checkMark(spec.mark); if (!m.ok) return m; }
    if ("encoding" in spec) { var e = checkEncoding(spec.encoding); if (!e.ok) return e; }
    if ("transform" in spec) { var t = checkTransform(spec.transform); if (!t.ok) return t; }
    if ("layer" in spec) {
      if (!Array.isArray(spec.layer)) return fail("the chart layers have an unrecognised shape");
      for (var i = 0; i < spec.layer.length; i++) { var l = checkLayerEntry(spec.layer[i]); if (!l.ok) return l; }
    }
    // A chart needs at least a mark (top-level or in every layer) to be drawable at all.
    if (!("mark" in spec) && !("layer" in spec)) return fail("the chart specification has no chart type");
    return OK;
  }

  /** `container` is a DOM element OR a CSS selector string (vegaEmbed accepts both; so does this). */
  function resolveContainer(container) {
    return typeof container === "string" ? document.querySelector(container) : container;
  }

  function showRejection(container, reason) {
    var el = resolveContainer(container);
    if (!el) return;
    var div = document.createElement("div");
    div.className = "p-note";
    div.textContent = "this chart was not drawn: " + reason;
    el.innerHTML = "";
    el.appendChild(div);
  }

  /** Accepts the raw value a render site found (an object, or a JSON string from a fenced
   * text block); parses a string first. Validates, then — only on success — calls vegaEmbed.
   * `themeConfig`, if given, is merged onto the VALIDATED spec's own `config` (the spec itself
   * can never carry `config`: it is not in TOP_LEVEL_KEYS) before embedding, so a caller's
   * light/dark theme merge happens after validation, never before it. Returns the vegaEmbed()
   * promise on success, or null if nothing was drawn (no error is thrown either way). */
  function renderChartSpec(container, rawSpec, embedOptions, themeConfig) {
    var spec = rawSpec;
    if (typeof rawSpec === "string") {
      try { spec = JSON.parse(rawSpec); } catch (e) { showRejection(container, "not valid JSON"); return null; }
    }
    var result = validateChartSpec(spec);
    if (!result.ok) { showRejection(container, result.reason); return null; }
    if (typeof window.vegaEmbed !== "function") { showRejection(container, "the chart library is not available"); return null; }
    var toEmbed = themeConfig ? Object.assign({}, spec, { config: Object.assign({}, themeConfig, spec.config || {}) }) : spec;
    return window.vegaEmbed(container, toEmbed, embedOptions);
  }

  window.validateChartSpec = validateChartSpec;
  window.renderChartSpec = renderChartSpec;
})();

# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""static/chart-render-guard.js: chart specs are validated against a list of allowed features
before they are drawn. An allow-list, not a deny-list — an unrecognised shape is refused, the
reason it's refused never echoes any part of the spec, and nothing is ever drawn from a spec
that failed validation.

Run under node; skipped when node is not installed (the Portal container has none)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

_JS = (Path(__file__).resolve().parent.parent / "static" / "chart-render-guard.js").read_text()
_VL = "https://vega.github.io/schema/vega-lite/v5.json"

_HARNESS = r"""
var window = {};
var document = { createElement: function() { return { appendChild: function() {}, style: {} }; } };
__JS__
function v(spec) { return window.validateChartSpec(spec); }
"""


def _run(expr: str):
    out = subprocess.run(["node", "-e", _HARNESS.replace("__JS__", _JS) + "\nconsole.log(JSON.stringify(" + expr + "));"],
                          capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout.strip().splitlines()[-1])


@pytest.fixture(autouse=True)
def _need_node():
    if shutil.which("node") is None:
        pytest.skip("node is not installed")


# ---- real-shape specs: every one of these must still draw --------------------------------
REAL_SPECS = {
    "bar": {"$schema": _VL, "title": "t", "data": {"values": [{"category": "A", "count": 1}]},
            "mark": {"type": "bar", "tooltip": True},
            "encoding": {"y": {"field": "category", "type": "nominal", "sort": "-x"},
                         "x": {"field": "count", "type": "quantitative"},
                         "color": {"field": "category", "type": "nominal", "legend": None},
                         "tooltip": [{"field": "category", "type": "nominal"}, {"field": "count", "type": "quantitative"}]}},
    "pie_donut": {"$schema": _VL, "title": "t", "data": {"values": [{"category": "A", "count": 1}]},
                  "mark": {"type": "arc", "tooltip": True, "innerRadius": 50},
                  "encoding": {"theta": {"field": "count", "type": "quantitative"},
                               "color": {"field": "category", "type": "nominal"}}},
    "multiseries_line": {"$schema": _VL, "title": "t", "data": {"values": [{"date": "2026-01", "assets": 1}]},
                         "transform": [{"fold": ["assets"], "as": ["series", "value"]}],
                         "mark": "line",
                         "encoding": {"x": {"field": "date", "type": "nominal"},
                                      "y": {"field": "value", "type": "quantitative", "stack": None},
                                      "color": {"field": "series", "type": "nominal"}}},
    "scatter": {"$schema": _VL, "title": "t", "data": {"values": [{"x": 1, "y": 2, "z": "a"}]},
                "mark": {"type": "point", "filled": True, "tooltip": True},
                "encoding": {"x": {"field": "x", "type": "quantitative"}, "y": {"field": "y", "type": "quantitative"},
                             "color": {"field": "z", "type": "nominal"}}},
    "funnel_bar_with_sort_list": {"$schema": _VL, "title": "t", "data": {"values": [{"stage": "A", "count": 1}]},
                                   "mark": {"type": "bar", "tooltip": True},
                                   "encoding": {"y": {"field": "stage", "type": "nominal", "sort": ["A", "B"]},
                                                "x": {"field": "count", "type": "quantitative"},
                                                "color": {"field": "stage", "type": "nominal", "sort": ["A", "B"], "legend": None}}},
    # Real shape: _mark_lower_bounds (format_set_executor.py) pops mark/encoding off the chart
    # into the first layer and keeps "data" at the top level, shared by both layers — a layer
    # never carries its own "data" in what pyegeria actually emits.
    "layered_with_filter": {"$schema": _VL, "title": "t", "data": {"values": [{"k": 1, "lowerBound": False}]},
                             "layer": [
                                 {"mark": {"type": "line", "point": True},
                                  "encoding": {"x": {"field": "k", "type": "quantitative"}, "y": {"field": "k", "type": "quantitative"}}},
                                 {"transform": [{"filter": "datum.lowerBound"}],
                                  "mark": {"type": "text", "dy": -10},
                                  "encoding": {"x": {"field": "k", "type": "quantitative"}, "y": {"field": "k", "type": "quantitative"}}},
                             ]},
    "vertical_bar_with_axis_angle": {"$schema": _VL, "title": "t", "data": {"values": [{"category": "A", "count": 1}]},
                                      "mark": {"type": "bar", "tooltip": True},
                                      "encoding": {"x": {"field": "category", "type": "nominal", "axis": {"labelAngle": -45}},
                                                   "y": {"field": "count", "type": "quantitative"}}},
}


@pytest.mark.parametrize("name", sorted(REAL_SPECS))
def test_real_shape_specs_are_accepted(name):
    result = _run("v(" + json.dumps(REAL_SPECS[name]) + ")")
    assert result["ok"] is True, f"{name}: {result.get('reason')}"


# ---- disallowed shapes: every one of these must be refused, with a reason that names no field
BAD_SPECS = {
    "params_with_on_trigger": {"$schema": _VL, "data": {"values": [{"k": 1}]},
                                "params": [{"name": "p", "value": 0, "on": [{"events": "timer", "update": "1"}]}],
                                "mark": "point", "encoding": {"x": {"field": "k", "type": "quantitative"}}},
    "signals_top_level": {"$schema": _VL, "data": [{"name": "t", "values": []}],
                           "signals": [{"name": "s", "update": "1"}]},
    "usermeta": {"$schema": _VL, "usermeta": {"embedOptions": {"mode": "vega"}},
                 "data": {"values": [{"k": 1}]}, "mark": "bar", "encoding": {"x": {"field": "k", "type": "quantitative"}}},
    "data_url": {"$schema": _VL, "data": {"url": "https://example.test/x.json"}, "mark": "bar",
                 "encoding": {"x": {"field": "k", "type": "quantitative"}}},
    "calculate_with_a_function_call": {"$schema": _VL, "data": {"values": [{"k": 1}]},
                                        "transform": [{"calculate": "now()", "as": "c"}],
                                        "mark": "bar", "encoding": {"x": {"field": "k", "type": "quantitative"}}},
    "filter_with_a_function_call": {"$schema": _VL, "data": {"values": [{"k": 1}]},
                                     "transform": [{"filter": "isValid(datum.k)"}],
                                     "mark": "bar", "encoding": {"x": {"field": "k", "type": "quantitative"}}},
    "filter_with_bracket_access": {"$schema": _VL, "data": {"values": [{"k": 1}]},
                                    "transform": [{"filter": "datum['k']"}],
                                    "mark": "bar", "encoding": {"x": {"field": "k", "type": "quantitative"}}},
    "filter_with_a_non_datum_identifier": {"$schema": _VL, "data": {"values": [{"k": 1}]},
                                            "transform": [{"filter": "window.k"}],
                                            "mark": "bar", "encoding": {"x": {"field": "k", "type": "quantitative"}}},
    "unknown_mark_type": {"$schema": _VL, "data": {"values": [{"k": 1}]}, "mark": "geoshape",
                           "encoding": {"x": {"field": "k", "type": "quantitative"}}},
    "unknown_encoding_channel": {"$schema": _VL, "data": {"values": [{"k": 1}]}, "mark": "bar",
                                  "encoding": {"longitude": {"field": "k", "type": "quantitative"}}},
    "unknown_top_level_key": {"$schema": _VL, "data": {"values": [{"k": 1}]}, "mark": "bar",
                               "encoding": {"x": {"field": "k", "type": "quantitative"}}, "autosize": "fit"},
    "unrecognised_field_type": {"$schema": _VL, "data": {"values": [{"k": 1}]}, "mark": "bar",
                                 "encoding": {"x": {"field": "k", "type": "geojson"}}},
    "non_vega_lite_schema": {"$schema": "https://vega.github.io/schema/vega/v5.json",
                              "data": [{"name": "t", "values": []}]},
    "not_an_object": "not even json-shaped",
    "no_mark_and_no_layer": {"$schema": _VL, "data": {"values": [{"k": 1}]}},
}


@pytest.mark.parametrize("name", sorted(BAD_SPECS))
def test_disallowed_shapes_are_rejected(name):
    result = _run("v(" + json.dumps(BAD_SPECS[name]) + ")")
    assert result["ok"] is False, f"{name}: wrongly accepted"
    assert isinstance(result["reason"], str) and result["reason"]
    # The reason is one of the guard's own fixed strings; it never contains the input's own
    # field/value text (which this corpus's identifiers, e.g. "longitude", "geoshape", would
    # show up as if it did).
    for leak in ("longitude", "geoshape", "autosize", "geojson", "window.k", "isValid", "now()"):
        assert leak not in result["reason"]


def test_render_chart_spec_never_calls_vega_embed_on_a_rejected_spec():
    harness = _HARNESS.replace("__JS__", _JS) + r"""
    var called = false;
    window.vegaEmbed = function() { called = true; return Promise.resolve({}); };
    var el = { innerHTML: '', appendChild: function(n) { this.innerHTML += n.textContent; }, style: {} };
    var out = window.renderChartSpec(el, """ + json.dumps(BAD_SPECS["params_with_on_trigger"]) + r""", {});
    console.log(JSON.stringify({ out: out, called: called, html: el.innerHTML }));
    """
    out = subprocess.run(["node", "-e", harness], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    result = json.loads(out.stdout.strip().splitlines()[-1])
    assert result["out"] is None
    assert result["called"] is False, "vegaEmbed must never be called on a rejected spec"
    assert result["html"].startswith("this chart was not drawn: ")


def test_render_chart_spec_merges_theme_config_only_after_validation_passes():
    harness = _HARNESS.replace("__JS__", _JS) + r"""
    var seenSpec = null;
    window.vegaEmbed = function(container, spec, opts) { seenSpec = spec; return Promise.resolve({}); };
    var el = { innerHTML: '', appendChild: function() {}, style: {} };
    window.renderChartSpec(el, """ + json.dumps(REAL_SPECS["bar"]) + r""", {}, { background: 'transparent' });
    console.log(JSON.stringify({ hasConfig: !!(seenSpec && seenSpec.config), config: seenSpec && seenSpec.config }));
    """
    out = subprocess.run(["node", "-e", harness], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    result = json.loads(out.stdout.strip().splitlines()[-1])
    assert result["hasConfig"] is True
    assert result["config"] == {"background": "transparent"}

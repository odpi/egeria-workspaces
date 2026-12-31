"""The Overview's Catalog Growth chart shows its snapshots in time order."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import overview_handler as ov  # noqa: E402


def test_the_snapshots_keep_their_order(monkeypatch):
    if not ov.generate_vega_line_chart:
        pytest.skip("this pyegeria has no line chart")
    series = [{"label": m, "date": f"2026-{i:02}-01", "assets": i, "terms": i, "governed": i, "products": i}
              for i, m in ((7, "Jul"), (8, "Aug"), (9, "Sep"), (10, "Oct"))]
    monkeypatch.setattr(ov, "_expert", lambda *a: None)
    monkeypatch.setattr(ov, "growth_series", lambda *a, **k: series)
    chart = ov._compute_growth("6m", 4, None, None, None, None)["growthChart"]
    assert [r["label"] for r in chart["data"]["values"]] == ["Jul", "Aug", "Sep", "Oct"]
    x = chart["encoding"]["x"]
    assert "sort" in x and x["sort"] is None          # null: as given, not by the alphabet

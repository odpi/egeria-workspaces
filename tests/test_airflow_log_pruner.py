"""Airflow log retention in compose-configs/optional-associated-runtimes/airflow-marquez.

  - prune_airflow_logs.py removes run folders and DAG processor day folders older than the retention, dated by
    their names, and leaves newer ones, undated DAG processor entries and symbolic links alone;
  - a run folder without a date in its name is dated by its modification time;
  - airflow-marquez.yaml runs the pruner, and airflow-init no longer changes ownership recursively under logs.
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AIRFLOW = ROOT / "compose-configs" / "optional-associated-runtimes" / "airflow-marquez"

_spec = importlib.util.spec_from_file_location("prune_airflow_logs", AIRFLOW / "prune_airflow_logs.py")
pal = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pal)

TODAY = dt.date(2026, 12, 6)


def _mk(p: Path) -> Path:
    p.mkdir(parents=True)
    (p / "attempt=1.log").write_text("x")
    return p


def test_prunes_old_run_and_processor_folders_and_keeps_new_ones(tmp_path):
    old_run = _mk(tmp_path / "dag_id=coco_feed" / "run_id=scheduled__2026-11-28T10:00:00+00:00" / "task_id=t")
    edge_run = _mk(tmp_path / "dag_id=coco_feed" / "run_id=manual__2026-11-29T00:00:00+00:00" / "task_id=t")
    new_run = _mk(tmp_path / "dag_id=coco_feed" / "run_id=scheduled__2026-12-05T10:00:00+00:00" / "task_id=t")
    old_day = _mk(tmp_path / "dag_processor" / "2026-11-01")
    new_day = _mk(tmp_path / "dag_processor" / "2026-12-06")
    other = _mk(tmp_path / "dag_processor" / "latest-notes")

    assert pal.prune(tmp_path, days=7, today=TODAY) == 2

    assert not old_run.parent.exists() and not old_day.exists()
    assert edge_run.exists() and new_run.exists() and new_day.exists() and other.exists()


def test_dry_run_removes_nothing(tmp_path):
    run = _mk(tmp_path / "dag_id=d" / "run_id=scheduled__2025-01-01T00:00:00+00:00")
    assert pal.prune(tmp_path, days=7, dry_run=True, today=TODAY) == 1
    assert run.exists()


def test_run_without_a_date_falls_back_to_modification_time(tmp_path):
    old = _mk(tmp_path / "dag_id=d" / "run_id=my_custom_run")
    new = _mk(tmp_path / "dag_id=d" / "run_id=another_custom_run")
    ten_days_ago = dt.datetime(2026, 11, 26, tzinfo=dt.timezone.utc).timestamp()
    os.utime(old, (ten_days_ago, ten_days_ago))
    today_ts = dt.datetime(2026, 12, 6, tzinfo=dt.timezone.utc).timestamp()
    os.utime(new, (today_ts, today_ts))
    assert pal.old_log_folders(tmp_path, days=7, today=TODAY) == [old]


def test_a_dated_name_wins_over_a_fresh_modification_time(tmp_path):
    # a start-up chown or copy can touch an old folder; its name still says how old it is
    run = _mk(tmp_path / "dag_id=d" / "run_id=scheduled__2026-10-01T00:00:00+00:00")
    os.utime(run, None)
    assert pal.old_log_folders(tmp_path, days=7, today=TODAY) == [run]


def test_symbolic_links_are_not_followed(tmp_path):
    outside = _mk(tmp_path / "outside" / "2020-01-01")
    (tmp_path / "logs" / "dag_processor").mkdir(parents=True)
    (tmp_path / "logs" / "dag_processor" / "2020-01-02").symlink_to(outside, target_is_directory=True)
    (tmp_path / "logs" / "dag_id=d").mkdir()
    (tmp_path / "logs" / "dag_id=d" / "run_id=scheduled__2020-01-01").symlink_to(outside)
    assert pal.prune(tmp_path / "logs", days=7, today=TODAY) == 0
    assert outside.exists()


def test_missing_logs_folder_is_not_an_error(tmp_path):
    assert pal.prune(tmp_path / "absent", days=7, today=TODAY) == 0


def test_compose_runs_the_pruner_and_init_does_not_walk_the_logs():
    text = (AIRFLOW / "airflow-marquez.yaml").read_text()
    assert re.search(r"^  airflow-log-pruner:\n", text, re.M)
    assert "AIRFLOW_LOG_RETENTION_DAYS" in text
    assert "/prune_airflow_logs.py" in text
    for line in text.splitlines():
        if "chown" in line and "-R" in line:
            assert "logs" not in line, line

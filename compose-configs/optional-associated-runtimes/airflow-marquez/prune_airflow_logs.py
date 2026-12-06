# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""Remove old Airflow log folders.

Airflow writes a folder for every DAG run (``logs/dag_id=<dag>/run_id=<run>/...``) and one per day for the
DAG processor (``logs/dag_processor/<YYYY-MM-DD>/``). Its configuration (see ``[logging]`` in airflow.cfg) has
no setting that removes old local log files, so without this the log folder grows without limit: the Coco
DAGs alone make about 10,000 run folders a day.

The age of a folder is read from its name, not from its modification time, because a start-up ``chown`` or a
copy can change the time and make an old folder look new:

* a run folder's name carries the run's date, e.g. ``run_id=scheduled__2026-12-06T10:00:00+00:00``;
* a DAG processor folder is named after its day, e.g. ``2026-12-06``.

A run folder whose name has no date (a run started with a custom run id) falls back to its modification time.

The airflow-log-pruner service in airflow-marquez.yaml runs this every hour. To run it once by hand:

    python prune_airflow_logs.py --logs-dir runtime-data/logs --days 7 --dry-run
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import shutil
import sys
import time
from pathlib import Path

DATE_IN_NAME = re.compile(r"(\d{4}-\d{2}-\d{2})")


def _date_from_name(name: str) -> dt.date | None:
    m = DATE_IN_NAME.search(name)
    if not m:
        return None
    try:
        return dt.date.fromisoformat(m.group(1))
    except ValueError:
        return None


def _folder_date(path: Path) -> dt.date | None:
    """The date a log folder belongs to: from its name, else from its modification time."""
    d = _date_from_name(path.name)
    if d is not None:
        return d
    try:
        return dt.datetime.fromtimestamp(path.stat().st_mtime, tz=dt.timezone.utc).date()
    except OSError:
        return None


def old_log_folders(logs_dir: Path, days: int, today: dt.date | None = None) -> list[Path]:
    """The folders under ``logs_dir`` dated more than ``days`` days before ``today``.

    Covers ``dag_id=*/run_id=*`` and ``dag_processor/<date>``. Symbolic links are never followed or listed.
    """
    today = today or dt.datetime.now(tz=dt.timezone.utc).date()
    cutoff = today - dt.timedelta(days=days)
    found: list[Path] = []

    def consider(path: Path, name_only: bool) -> None:
        if path.is_symlink() or not path.is_dir():
            return
        d = _date_from_name(path.name) if name_only else _folder_date(path)
        if d is not None and d < cutoff:
            found.append(path)

    if not logs_dir.is_dir():
        return found
    for dag_dir in sorted(logs_dir.glob("dag_id=*")):
        if dag_dir.is_symlink() or not dag_dir.is_dir():
            continue
        for run_dir in sorted(dag_dir.glob("run_id=*")):
            consider(run_dir, name_only=False)
    processor_dir = logs_dir / "dag_processor"
    if processor_dir.is_dir() and not processor_dir.is_symlink():
        for day_dir in sorted(processor_dir.iterdir()):
            consider(day_dir, name_only=True)  # only folders named after a day; anything else is left alone
    return found


def prune(logs_dir: Path, days: int, dry_run: bool = False, today: dt.date | None = None) -> int:
    """Remove the old folders; returns how many were removed (or would be, with ``dry_run``)."""
    folders = old_log_folders(logs_dir, days, today)
    if not dry_run:
        for folder in folders:
            shutil.rmtree(folder, ignore_errors=True)
    return len(folders)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--logs-dir", type=Path, default=Path(os.environ.get("AIRFLOW_LOGS_DIR", "/opt/airflow/logs")))
    p.add_argument("--days", type=int, default=int(os.environ.get("AIRFLOW_LOG_RETENTION_DAYS", "7")),
                   help="keep this many days of logs (default 7, or AIRFLOW_LOG_RETENTION_DAYS)")
    p.add_argument("--every", type=int, default=0, metavar="SECONDS",
                   help="repeat every SECONDS seconds; 0 (the default) runs once")
    p.add_argument("--dry-run", action="store_true", help="count the folders, remove nothing")
    args = p.parse_args(argv)
    if args.days < 1:
        p.error("--days must be at least 1")
    while True:
        n = prune(args.logs_dir, args.days, args.dry_run)
        verb = "would remove" if args.dry_run else "removed"
        print(f"{dt.datetime.now(tz=dt.timezone.utc):%Y-%m-%dT%H:%M:%SZ} {verb} {n} log folders older than "
              f"{args.days} days from {args.logs_dir}", flush=True)
        if args.every <= 0:
            return 0
        time.sleep(args.every)


if __name__ == "__main__":
    sys.exit(main())

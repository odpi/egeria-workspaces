"""A password must not reach argv, a log line, or an unauthenticated log route.

Placeholder values only: no real password appears in this file.
"""
import io
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TREES = ["egeria-quickstart", "egeria-freshstart"]
PW = "PLACEHOLDER-NOT-A-PASSWORD"
MODULES = ("egeria_auth", "bootstrap_batches", "portal_logging", "bootstrap_admin_handler", "demo_feedback_handler")


def _handler_dir(tree):
    return ROOT / "compose-configs" / tree / "PyegeriaWebHandler"


@pytest.fixture
def tree_modules(request, monkeypatch):
    """The handler modules of one tree, imported fresh."""
    tree = request.param
    for m in MODULES:
        sys.modules.pop(m, None)
    monkeypatch.syspath_prepend(str(_handler_dir(tree)))
    yield tree
    for m in MODULES:
        sys.modules.pop(m, None)


by_tree = pytest.mark.parametrize("tree_modules", TREES, indirect=True)


@by_tree
def test_the_dr_egeria_command_line_never_holds_the_password(tree_modules, monkeypatch, tmp_path):
    import bootstrap_batches as bb
    monkeypatch.setenv("EGERIA_BOOTSTRAP_PASSWORD_SOMEUSER", PW)
    doc = tmp_path / "a.md"
    doc.write_text("## Create Glossary\n")
    argv, cwd, env = bb.run_command(doc, "someuser")
    assert PW not in " ".join(argv) and "--user_pass" not in argv
    assert "--userid" in argv and "someuser" in argv
    assert env is not None and env["EGERIA_USER_PASSWORD"] == PW and env["EGERIA_USER"] == "someuser"


@by_tree
def test_no_declared_user_still_turns_traceback_values_off(tree_modules, tmp_path):
    import bootstrap_batches as bb
    doc = tmp_path / "a.md"
    doc.write_text("## Create Glossary\n")
    argv, _, env = bb.run_command(doc, None)
    assert "--userid" not in argv
    assert env.get("EGERIA_USER_PASSWORD") == os.environ.get("EGERIA_USER_PASSWORD")   # inherited, nothing added
    assert env["LOGURU_DIAGNOSE"] == "False" and env["LOGURU_BACKTRACE"] == "False"


@by_tree
def test_a_logged_exception_with_a_password_in_scope_does_not_reach_the_bootstrap_log(tree_modules, monkeypatch, tmp_path):
    """bootstrap.log's sink uses loguru's default format, which prints a traceback; with diagnose on it would print locals."""
    log = tmp_path / "bootstrap.log"
    monkeypatch.setenv("PYEGERIA_BOOTSTRAP_LOG", str(log))
    import bootstrap_batches as bb
    from loguru import logger

    def sign_in():
        user_pwd = PW
        return user_pwd + 1   # fails on a line that names user_pwd: a diagnostic traceback prints its value
    try:
        sign_in()
    except TypeError:
        logger.patch(lambda r: r.update(name="bootstrap_batches")).opt(exception=True).info("sign in failed")
    logger.complete()
    text = log.read_text()
    assert "sign in failed" in text and "TypeError" in text
    assert PW not in text


def _call_text(src: str, start: int) -> str:
    depth = 0
    for i in range(start, len(src)):
        depth += src[i] == "("
        depth -= src[i] == ")"
        if depth == 0:
            return src[start:i + 1]
    return src[start:]


def test_every_portal_log_sink_turns_diagnose_and_backtrace_off():
    legacy = {"dr_egeria_md_bdl.py", "dr_egeria_md_prev.py"}   # not imported by the Portal; kept out of the shared list
    bad = []
    for tree in TREES:
        for py in _handler_dir(tree).glob("*.py"):
            if py.name in legacy:
                continue
            src = py.read_text(encoding="utf-8")
            for m in re.finditer(r"\blogger\.add\(", src):
                call = _call_text(src, m.end() - 1)
                if "diagnose=False" not in call or "backtrace=False" not in call:
                    bad.append(f"{tree}/{py.name}: {call[:60]!r}")
    assert not bad, "\n".join(bad)


@pytest.mark.parametrize("tree", TREES)
def test_the_token_route_logs_no_traceback_with_locals(tree):
    src = (_handler_dir(tree) / "tech_catalog_handler.py").read_text(encoding="utf-8")
    start = src.index("async def get_egeria_bearer_token")
    nxt = re.search(r"\n(?:@router|async def |def )", src[start + 10:])
    body = src[start:start + 10 + nxt.start()] if nxt else src[start:]
    assert "logger.exception" not in body and "user_pwd" in body   # the guard is meaningful: the password is in scope
    assert "logger.error(" in body


@by_tree
def test_the_log_routes_need_an_administrator(tree_modules, monkeypatch):
    fastapi = pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    import bootstrap_admin_handler as bah
    import demo_feedback_handler as dfh
    app = fastapi.FastAPI()
    app.include_router(bah.router)
    monkeypatch.setattr(bah.bb, "tail_log", lambda n: ["a line"])
    monkeypatch.setattr(bah.bb, "tail_dr_egeria_issues", lambda n: ["an issue"])
    client = TestClient(app)
    monkeypatch.setattr(dfh, "_is_admin", lambda request: False)
    assert client.get("/api/bootstrap/log").status_code == 403
    assert client.get("/api/bootstrap/log/issues").status_code == 403
    monkeypatch.setattr(dfh, "_is_admin", lambda request: True)
    assert client.get("/api/bootstrap/log").json() == {"lines": ["a line"]}
    assert client.get("/api/bootstrap/log/issues").json() == {"lines": ["an issue"]}


CHILD = """
import sys
from loguru import logger
logger.remove()
logger.add(sys.argv[1], level="INFO")   # no diagnose argument, as pyegeria's own file sink: the default comes from LOGURU_DIAGNOSE
def sign_in():
    user_pwd = sys.argv[2]
    return user_pwd + 1
try:
    sign_in()
except TypeError:
    logger.exception("sign in failed")
logger.complete()
"""


def _child_file(tmp_path: Path) -> Path:
    """The child as a real file: loguru's diagnose annotates values from the failing line's source, which a `python -c`
    frame may not have on every Python version, so a -c child could pass (or fail) for the wrong reason."""
    path = tmp_path / "child.py"
    path.write_text(CHILD, encoding="utf-8")
    return path


@by_tree
def test_a_child_that_logs_a_password_in_scope_does_not_write_it_to_its_own_file_log(tree_modules, monkeypatch, tmp_path):
    """The dr_egeria child has pyegeria's file sink, which sets no diagnose. The child's environment must turn it off."""
    import bootstrap_batches as bb
    monkeypatch.setenv("EGERIA_BOOTSTRAP_PASSWORD_SOMEUSER", PW)
    doc = tmp_path / "a.md"
    doc.write_text("## x\n")
    for userid in ("someuser", None):                       # the declared-user path and the no-user path
        _, _, env = bb.run_command(doc, userid)
        log = tmp_path / f"child-{userid}.log"
        subprocess.run([sys.executable, str(_child_file(tmp_path)), str(log), PW], env=env, check=True, capture_output=True)
        text = log.read_text()
        assert "sign in failed" in text and "TypeError" in text
        assert PW not in text


def test_without_the_environment_the_child_would_have_leaked(tmp_path):
    """The guard is meaningful: the same child with the loguru default (diagnose on) does write it."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("LOGURU_")}
    log = tmp_path / "child.log"
    subprocess.run([sys.executable, str(_child_file(tmp_path)), str(log), PW], env=env, check=True, capture_output=True)
    assert PW in log.read_text()


@pytest.mark.parametrize("tree,file", [("egeria-quickstart", "egeria-quickstart.yaml"), ("egeria-freshstart", "egeria-freshstart.yaml")])
def test_the_portal_service_sets_loguru_diagnose_and_backtrace_off(tree, file):
    text = (ROOT / "compose-configs" / tree / file).read_text(encoding="utf-8")
    service = "  pyegeria-web:\n" if tree == "egeria-quickstart" else "  freshstart-pyegeria-web:\n"
    block = text[text.index(service):]
    env = block[block.index("    environment:"):][:1500]   # the service's own environment block, near its top
    assert 'LOGURU_DIAGNOSE: "false"' in env and 'LOGURU_BACKTRACE: "false"' in env

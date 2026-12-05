"""cc-hp01 fork: AUTOHARNESS_ON master switch."""
import io
import json
import os
import subprocess
import sys
from pathlib import Path

from autoharness import config
from autoharness.hook import dispatch
from autoharness.stage_skill import server

SRC = str(Path(__file__).resolve().parents[1] / "src")


def _env(**extra):
    env = {k: v for k, v in os.environ.items()
           if k not in ("AUTOHARNESS_ON", config.CHILD_SESSION_ENV)}
    env["PYTHONPATH"] = SRC
    env.update(extra)
    return env


def _enabled_in_child(**extra):
    r = subprocess.run([sys.executable, "-c", "from autoharness import config; print(config.ENABLED)"],
                       env=_env(**extra), capture_output=True, text=True, check=True)
    return r.stdout.strip()


def test_off_by_default():
    assert _enabled_in_child() == "False"


def test_on_with_switch_or_child_session():
    assert _enabled_in_child(AUTOHARNESS_ON="1") == "True"
    assert _enabled_in_child(**{config.CHILD_SESSION_ENV: "1"}) == "True"
    assert _enabled_in_child(AUTOHARNESS_ON="0") == "False"


def test_main_is_inert_when_off(monkeypatch):
    monkeypatch.setattr(config, "ENABLED", False)
    called = []
    monkeypatch.setattr(dispatch, "dispatch", lambda *a, **k: called.append(a))
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"hook_event_name": "Stop"})))
    assert dispatch.main() == 0
    assert called == []


def test_dispatch_process_exits_without_output_when_off():
    event = json.dumps({"hook_event_name": "SessionStart", "session_id": "x", "cwd": "."})
    r = subprocess.run([sys.executable, "-m", "autoharness.hook.dispatch"], input=event,
                       env=_env(), capture_output=True, text=True, timeout=30)
    assert r.returncode == 0
    assert r.stdout == "" and r.stderr == ""


def test_stage_skill_lists_no_tools_when_off(monkeypatch):
    monkeypatch.setattr(config, "ENABLED", False)
    resp = server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, run_id="r")
    assert resp["result"]["tools"] == []
    monkeypatch.setattr(config, "ENABLED", True)
    resp = server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, run_id="r")
    assert [t["name"] for t in resp["result"]["tools"]] == [server.TOOL_NAME]

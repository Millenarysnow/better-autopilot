import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# Tests that time a fake game against the wall clock. Hosted macOS CI runners have coarse timers: a 50 ms time.sleep
# takes 90-210 ms there (measured 2026-10-10, with or without QoS user-interactive and an App Nap opt-out; Linux runners
# sleep 50 ms), so the runtime ticks about 7 times a second instead of 20. They run everywhere else, real Macs included.
wall_clock = pytest.mark.skipif(sys.platform == "darwin" and os.environ.get("GITHUB_ACTIONS") == "true",
                                reason="hosted macOS runners' timers are coarse (a 50 ms sleep takes 90-210 ms)")


@pytest.fixture(autouse=True)
def no_background_researcher(monkeypatch):
    """A test's fake episodes never wake the background researcher (agents/researcher.py): with a key in this
    machine's environment it would call a real model. Its own tests start one with a fake model."""
    monkeypatch.setenv("AUTOPILOT_RESEARCHER", "0")


@pytest.fixture(autouse=True)
def no_dotenv(monkeypatch):
    """Tests never load the clone's .env or inherit its process settings."""
    import dotenv

    monkeypatch.setattr(dotenv, "load_dotenv", lambda *args, **kwargs: False)


@pytest.fixture(autouse=True)
def no_user_settings(tmp_path, monkeypatch):
    """Give each test an isolated autopilot.env and a clean coding agent configuration."""
    from autopilot import account, cli

    monkeypatch.setattr(cli, "load_user_keys", lambda: None)
    monkeypatch.setattr(account, "_user_env_path", lambda: str(tmp_path / "autopilot.env"))
    monkeypatch.setattr(account, "_from_user_env", {})
    for name in ("AUTOPILOT_AGENT", "AUTOPILOT_OPENCODE_PROVIDER", "AUTOPILOT_MODEL", "AUTOPILOT_JEV_MODEL"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def no_jev_kinds(monkeypatch):
    """Tests never ask Jev the kind of a run (autopilot/cli.py classify): its first words decide, never a test. The
    real classify is the fixture's value, for a test of it."""
    from autopilot import cli

    real = cli.classify
    monkeypatch.setattr(cli, "classify", lambda prompt, client=None: (cli.kind_by_words(prompt), False))
    return real


@pytest.fixture(autouse=True)
def own_preferences(tmp_path, monkeypatch):
    """Tests read the first-run setup's choices from a file of their own (none at first), never this machine's."""
    from autopilot import account

    path = tmp_path / "preferences.json"
    monkeypatch.setattr(account, "_preferences_path", lambda: str(path))
    return path


@pytest.fixture
def write_jev(own_preferences):
    """Save a local test configuration with optional field overrides."""
    def write(**fields):
        jev = {"base_url": "http://127.0.0.1:9", "api_key": "test-decision-1234", "model": "jev-test", **fields}
        own_preferences.write_text(json.dumps({"jev": jev}), encoding="utf-8")
        return jev

    return write


@pytest.fixture(autouse=True)
def no_real_assistants(tmp_path, monkeypatch):
    """Tests never change this machine's Claude Code or Codex (autopilot/connect.py, which `autopilot uninstall` runs
    too): their homes are folders of the test's own, and the `claude` command is never run ("ran" lists what would
    have been, answered by "answers": {command's first words: (code, output)}, else (None, "not here"))."""
    from autopilot import connect

    home = tmp_path / "assistants"
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(home / "claude"))
    monkeypatch.setenv("CODEX_HOME", str(home / "codex"))
    monkeypatch.setattr(connect, "agents_home", lambda: str(home / "agents"))
    state = {"ran": [], "answers": {}, "home": home}

    def run(cmd):
        state["ran"].append(list(cmd))
        return state["answers"].get(" ".join(cmd[:3]), (None, "not here"))

    monkeypatch.setattr(connect, "run", run)
    return state


@pytest.fixture(autouse=True)
def no_real_uv(monkeypatch):
    """Tests never uninstall this machine's `autopilot` command (autopilot/uninstall.py): uninstall(exe=None) looks uv
    up (None isn't "no uv"), and a test calling it removed the real uv tool, so here there is no uv, and any call to the
    real one fails the test. A test of uv's tools sets its own stand-ins (_uv, uv) over these."""
    from autopilot import uninstall

    monkeypatch.setattr(uninstall, "uv", lambda: None)
    monkeypatch.setattr(uninstall, "_uv", lambda exe, *args: pytest.fail(f"a test ran the real uv: {args}"))


@pytest.fixture
def in_tmp(tmp_path, monkeypatch):
    """Run in an empty directory, so files a test writes go there."""
    monkeypatch.chdir(tmp_path)
    return tmp_path


class FakeGame:
    """Answers bridge requests the way the plugin does, for a tiny made-up world."""

    def __init__(self):
        self.props = {
            "/Game/L.L:PersistentLevel.Player_C_0": {"Health": 100, "MaxHealth": 100,
                                                     "JumpAction": "/Game/IA_Jump.IA_Jump"},
            "/Game/L.L:PersistentLevel.Player_C_0.Cargo": {"Capacity": 7, "Items": []},
        }
        self.time = 1.0
        self.paused = False
        self.running = True
        self.log = []  # (op, args) of every request

    def answer(self, op, args):
        self.log.append((op, args))
        if op == "ping":
            return {"game_time": self.time}
        if op == "context":
            return {"world": "/Game/L.L", "character": "/Game/L.L:PersistentLevel.Player_C_0",
                    "controller": "/Game/L.L:PersistentLevel.PC_0", "input_subsystem": "/Engine/Transient.EIS_0",
                    "game_name": "fakegame", "host": "game", "session_running": self.running,
                    "paused": self.paused, "game_time": self.time}
        if op == "session":
            if args.get("action") == "restart":
                self.time = 0.0
            return {"running": self.running}
        if op in ("input", "pause", "timestep", "detectors"):
            return {}
        if op == "move":
            self.time += args.get("seconds", 0)
            return {"moved": 100.0}
        if op == "rc":
            body = args["body"]
            path = body.get("objectPath")
            if args["verb"] == "property":
                if path not in self.props:
                    raise KeyError(f"Object {path} does not exist")
                if "propertyValue" in body:
                    self.props[path].update(body["propertyValue"])
                    return {}
                name = body.get("propertyName")
                return {name: self.props[path][name]} if name else dict(self.props[path])
            if args["verb"] == "call":
                if body["functionName"] == "GetTimeSeconds":
                    return {"ReturnValue": self.time}
                if body["functionName"] == "GetGameName":
                    return {"ReturnValue": "fakegame"}
                return {"ReturnValue": None}
        raise KeyError(f"unknown op {op}")


def connect(link, game, events=()):
    """Wire a Link to a FakeGame: requests are answered at once, in order, like the plugin does."""

    def send(frame):
        if frame.get("type") != "request":
            return
        try:
            result = game.answer(frame["op"], frame["args"])
            link.feed({"type": "response", "id": frame["id"], "ok": True, "result": result, "t": game.time})
        except KeyError as e:
            link.feed({"type": "response", "id": frame["id"], "ok": False, "status": 400,
                       "error": str(e).strip("'\""), "t": game.time})

    link._send = send
    for e in events:
        link.feed({"type": "events", "events": [e], "t": game.time})
    return link

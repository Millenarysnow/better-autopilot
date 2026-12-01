"""The agent and model a run plays with, picked in the plugin's run box (autopilot/run_choice.py): offered on the
account frame (never to Aura's bundled plugin), remembered for the machine with save_preferences, and used by the runs
the tab starts. No key, no network, no model: fake agents and a simulated plugin."""

import json
import queue
import threading
import time
import types

import pytest

from autopilot import account, aura, cli, run_choice

OPUS, GPT = "claude-opus-5-5", "gpt-6.1-sol"


class Link:
    """A plugin's link as account.handle and run_prompt see it: what it was sent, its connection's mode."""

    def __init__(self, mode=None, loopback=True):
        self.mode, self.loopback = mode, loopback
        self.hello = {"project": "Farm", "share": False}
        self.auth_token = None
        self.sent = []

    def send(self, frame):
        self.sent.append(frame)

    def status(self, text):
        self.sent.append({"type": "status", "text": text})

    def frames(self, kind):
        return [f for f in self.sent if f.get("type") == kind]


@pytest.fixture
def machine(monkeypatch, own_preferences):
    """This machine as the first-run setup left it (own keys, nothing remembered), with every agent able to play here;
    write(**values) sets autopilot.env, ready(**agents) says which agents can play."""
    monkeypatch.delenv("AUTOPILOT_AURA_URL", raising=False)
    monkeypatch.setattr(aura, "client_session", lambda *a, **k: (None, None))
    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "TYPESAFE_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    own_preferences.write_text(json.dumps({"version": 1, "onboarded": True, "access": "own_keys"}))
    can = {"opencode": True, "claude": True, "codex": True}
    monkeypatch.setattr(aura, "bun_ready", lambda: can["opencode"])
    monkeypatch.setattr(aura, "codex_ready", lambda: can["codex"])
    monkeypatch.setattr(run_choice, "claude_ready", lambda: can["claude"])
    monkeypatch.setattr(run_choice, "_cli_model", None)

    def write(**values):
        with open(account._user_env_path(), "w", encoding="utf-8") as f:
            f.writelines(f"{k}={v}\n" for k, v in values.items())

    write(AUTOPILOT_AGENT="claude", TYPESAFE_API_KEY="dummy-decision-0001", ANTHROPIC_API_KEY="dummy-anthropic-0001")
    return types.SimpleNamespace(write=write, ready=can.update, prefs=own_preferences)


def ids(frame):
    return [a["id"] for a in frame["run_choices"]["agents"]]


def test_the_frame_offers_the_agents_the_saved_key_can_play(machine, monkeypatch):
    frame = account.state(Link())
    assert ids(frame) == ["opencode", "claude"]  # (an Anthropic key: no Codex)
    assert frame["run_choices"]["agents"][1] == {"id": "claude", "label": "Claude Code",
                                                 "models": [{"id": OPUS, "label": "Claude Opus 5.5"}]}
    assert frame["run_choices"]["chosen"] == {"agent": "claude", "model": OPUS}  # (the setup's agent first)
    machine.ready(claude=False)  # (no claude extra)
    assert ids(account.state(Link())) == ["opencode"]
    assert account.state(Link())["run_choices"]["chosen"] == {"agent": "opencode", "model": OPUS}
    machine.write(AUTOPILOT_AGENT="codex", OPENAI_API_KEY="dummy-openai-0001")
    assert ids(account.state(Link())) == ["codex"]  # (OpenCode's provider is still Anthropic: not the key's)
    machine.write(AUTOPILOT_AGENT="opencode", AUTOPILOT_OPENCODE_PROVIDER="openai", OPENAI_API_KEY="dummy-openai-0001")
    frame = account.state(Link())
    assert ids(frame) == ["opencode", "codex"]
    assert frame["run_choices"]["agents"][1]["models"] == [{"id": GPT, "label": "GPT-6.1 Sol"}]
    machine.ready(codex=False, opencode=False)
    assert account.state(Link())["run_choices"] == {"agents": [], "chosen": None}
    # AUTOPILOT_MODEL (or serve's --model) is the model the picker starts on, listed first
    machine.ready(codex=True)
    monkeypatch.setenv("AUTOPILOT_MODEL", "gpt-6.2-test")
    frame = account.state(Link())
    assert frame["run_choices"]["agents"][0]["models"] == [{"id": "gpt-6.2-test", "label": "gpt-6.2-test"},
                                                           {"id": GPT, "label": "GPT-6.1 Sol"}]
    assert frame["run_choices"]["chosen"] == {"agent": "codex", "model": "gpt-6.2-test"}


def test_a_saved_choice_is_remembered_for_the_machine_and_every_link_sees_it(machine):
    env_before = open(account._user_env_path(), encoding="utf-8").read()
    link = Link()
    pick = {"agent": "opencode", "model": OPUS}
    assert account.handle(link, {"type": "save_preferences", "run_choice": pick}, None)
    assert link.frames("preferences_saved") == [{"type": "preferences_saved", "ok": True}]
    assert link.frames("account")[-1]["run_choices"]["chosen"] == pick
    prefs = json.loads(machine.prefs.read_text())
    assert prefs["run_choice"] == {"own_keys": pick} and prefs["access"] == "own_keys"
    assert "share_data" not in prefs  # (sharing isn't touched by a run choice)
    # Another editor's link, another project: the same choice
    other = Link()
    other.hello = {"project": "Castle"}
    account.send_state(other)
    assert other.frames("account")[-1]["run_choices"]["chosen"] == pick
    # The setup's agent in autopilot.env is left alone (the setup stays the terminal's default)
    assert open(account._user_env_path(), encoding="utf-8").read() == env_before
    # Sharing and the run choice in one frame: both saved
    assert account.handle(link, {"type": "save_preferences", "share": False,
                                 "run_choice": {"agent": "claude", "model": OPUS}}, None)
    prefs = json.loads(machine.prefs.read_text())
    assert prefs["share_data"] is False and prefs["run_choice"]["own_keys"] == {"agent": "claude", "model": OPUS}


def test_a_choice_that_isnt_offered_is_refused_and_nothing_is_saved(machine):
    before = machine.prefs.read_text()
    for pick, why in (({"agent": "gpt", "model": OPUS}, "gpt"), ({"agent": "codex", "model": GPT}, "codex"),
                      ({"agent": "claude", "model": "claude-nope"}, "claude-nope"), ("claude", "agent"),
                      ({"agent": "claude"}, "model")):
        link = Link()
        account.handle(link, {"type": "save_preferences", "run_choice": pick}, None)
        saved = link.frames("preferences_saved")
        assert saved[0]["ok"] is False and why in saved[0]["message"], (pick, saved)
        assert machine.prefs.read_text() == before
    link = Link(loopback=False)  # (only from this machine, as every setup frame)
    account.handle(link, {"type": "save_preferences", "run_choice": {"agent": "claude", "model": OPUS}}, None)
    assert link.frames("preferences_saved")[0]["ok"] is False and machine.prefs.read_text() == before
    link = Link()  # (a bad share with a good choice: nothing saved)
    account.handle(link, {"type": "save_preferences", "share": "no", "run_choice": {"agent": "claude", "model": OPUS}},
                   None)
    assert link.frames("preferences_saved")[0]["ok"] is False and machine.prefs.read_text() == before


def test_aura_s_bundled_plugin_is_offered_no_choice_and_cant_save_one(machine):
    link = Link(mode=aura.AURA_VERIFICATION)
    account.send_state(link)
    assert "run_choices" not in link.frames("account")[-1]
    before = machine.prefs.read_text()
    account.handle(link, {"type": "save_preferences", "run_choice": {"agent": "claude", "model": OPUS}}, None)
    assert link.frames("preferences_saved")[0]["ok"] is False and machine.prefs.read_text() == before
    # ... while a standalone plugin on the Aura app's agent service ("Use with Aura": no mode) is offered one
    assert "run_choices" in account.state(Link(mode=None))


@pytest.fixture
def played(machine, monkeypatch, tmp_path):
    """run_prompt with fake agents: what agents.select was asked for and the model implement was given."""
    monkeypatch.setattr(cli.codexmod, "MEMORY", str(tmp_path / "memory"))
    monkeypatch.setattr(cli, "prepare", lambda link, *a, **k: ("Farm", object()))
    monkeypatch.setattr(cli.runtime, "jev_client", lambda: None)
    seen = []

    def select(name=None):
        def implement(*a, model=None, **k):
            seen[-1]["model"] = model
            return {"outcome": "achieved", "summary": "", "evidence": []}

        seen.append({"agent": name})
        return types.SimpleNamespace(implement=implement)

    monkeypatch.setattr(cli.agents, "select", select)
    return seen


def test_a_start_frames_agent_and_model_play_the_run(machine, played):
    machine.write(AUTOPILOT_AGENT="opencode", AUTOPILOT_OPENCODE_PROVIDER="openai", OPENAI_API_KEY="dummy-openai-0001",
                  TYPESAFE_API_KEY="dummy-decision-0001")
    assert cli.run_prompt(Link(), "Sell three crops", choice={"agent": "codex", "model": GPT}) == 0
    assert played == [{"agent": "codex", "model": GPT}]
    # The agent alone: its first model
    cli.run_prompt(Link(), "Sell three crops", choice={"agent": "codex"})
    assert played[-1] == {"agent": "codex", "model": GPT}


def test_the_order_is_the_run_box_s_pick_then_the_model_flag_then_the_remembered_pair(machine, played, monkeypatch):
    machine.prefs.write_text(json.dumps({"access": "own_keys", "run_choice": {"own_keys": {"agent": "opencode",
                                                                                           "model": OPUS}}}))
    cli.run_prompt(Link(), "Sell three crops", choice={})  # (no --model: the remembered pair)
    assert played[-1] == {"agent": "opencode", "model": OPUS}
    cli.run_prompt(Link(), "Sell three crops", model="from-the-command-line", choice={})  # (--model, no pair)
    assert played[-1] == {"agent": None, "model": "from-the-command-line"}
    cli.run_prompt(Link(), "Sell three crops", model="from-the-command-line",
                   choice={"agent": "claude", "model": OPUS})  # (the run box's pick wins over both)
    assert played[-1] == {"agent": "claude", "model": OPUS}
    # AUTOPILOT_MODEL (the environment's or autopilot.env's) is a default, not a model asked for by hand: the
    # remembered pair still plays; with nothing remembered it plays as before (the agent reads it)
    monkeypatch.setenv("AUTOPILOT_MODEL", "from-the-environment")
    cli.run_prompt(Link(), "Sell three crops", choice={})
    assert played[-1] == {"agent": "opencode", "model": OPUS}
    cli.run_prompt(Link(), "Sell three crops", model="from-the-command-line", choice={})  # (--model still wins)
    assert played[-1] == {"agent": None, "model": "from-the-command-line"}
    machine.prefs.write_text(json.dumps({"access": "own_keys"}))
    cli.run_prompt(Link(), "Sell three crops", choice={})
    assert played[-1] == {"agent": None, "model": None}


def test_the_run_box_starts_on_the_model_flag_before_the_remembered_pair(machine, monkeypatch):
    machine.prefs.write_text(json.dumps({"access": "own_keys", "run_choice": {"own_keys": {"agent": "opencode",
                                                                                           "model": OPUS}}}))
    assert account.state(Link())["run_choices"]["chosen"] == {"agent": "opencode", "model": OPUS}
    run_choice.started_with("from-the-command-line")
    assert account.state(Link())["run_choices"]["chosen"] == {"agent": "claude", "model": "from-the-command-line"}
    run_choice.started_with(None)
    # AUTOPILOT_MODEL in autopilot.env: a pick saved right after it is what the run box starts on (no snap back)
    machine.write(AUTOPILOT_AGENT="claude", TYPESAFE_API_KEY="dummy-decision-0001",
                  ANTHROPIC_API_KEY="dummy-anthropic-0001", AUTOPILOT_MODEL="from-the-environment")
    link = Link()
    account.handle(link, {"type": "save_preferences", "run_choice": {"agent": "opencode", "model": OPUS}}, None)
    assert link.frames("account")[-1]["run_choices"]["chosen"] == {"agent": "opencode", "model": OPUS}
    machine.prefs.write_text(json.dumps({"access": "own_keys"}))  # (nothing remembered: it starts on that model)
    assert account.state(Link())["run_choices"]["chosen"] == {"agent": "claude", "model": "from-the-environment"}


def test_a_pair_that_cant_play_here_falls_back_to_today_s_rule_and_says_why(machine, played):
    machine.prefs.write_text(json.dumps({"access": "own_keys", "run_choice": {"own_keys": {"agent": "claude",
                                                                                           "model": OPUS}}}))
    machine.ready(claude=False)  # (the claude extra went since it was picked)
    link = Link()
    cli.run_prompt(link, "Sell three crops", choice={})
    assert played == [{"agent": None, "model": None}]
    assert any("can't play" in f["text"] for f in link.frames("status")), link.sent
    link = Link()
    cli.run_prompt(link, "Sell three crops", model="from-the-command-line",
                   choice={"agent": "opencode", "model": "claude-nope"})
    assert played[-1] == {"agent": None, "model": "from-the-command-line"}
    assert any("claude-nope" in f["text"] for f in link.frames("status")), link.sent


def test_through_aura_the_start_frames_agent_changes_nothing(machine, monkeypatch, played):
    monkeypatch.setenv("AUTOPILOT_AURA_URL", "https://aura.test/")
    for k in aura.RUN_ENV:
        monkeypatch.delenv(k, raising=False)
    calls = []

    class FakeAura:
        def post(self, url, json=None, headers=None, timeout=None):
            calls.append((url, json))
            body = ({"run_id": "r_1", "token": "grt1.run-token", "expires_at": "", "finish": "https://aura.test/f",
                     "relay": {"anthropic": "https://aura.test/a", "typesafe": "https://aura.test/t"}}
                    if url.endswith("/api/autopilot/runs") else {"billed": True, "usd": 0.5})
            return types.SimpleNamespace(status_code=200, json=lambda: body, text="")

    monkeypatch.setattr(cli.aura.requests, "Session", FakeAura)
    link = Link()
    link.auth_token = "aura-session"
    machine.prefs.write_text(json.dumps({"access": "own_keys", "run_choice": {"aura": {"agent": "codex",
                                                                                       "model": GPT}}}))
    cli.run_prompt(link, "Sell three crops", choice={"agent": "codex", "model": GPT})
    cli.run_prompt(link, "Sell three crops")
    assert played[0] == played[1] and played[0]["agent"] != "codex"
    starts = [body for url, body in calls if url.endswith("/api/autopilot/runs")]
    assert starts[0] == starts[1] and "model" not in starts[0] and "agent" not in starts[0]


class ServedPlugin(Link):
    """Enough of a plugin for the serve loop: the frames it says, one at a time."""

    def __init__(self):
        super().__init__()
        self.hello = {"project": "Farm", "host": "editor", "features": []}
        self.current = self
        self.messages = queue.Queue()
        self.done = threading.Event()

    def request(self, op, args=None, timeout=None):
        return {"running": True}

    def next_message(self, timeout=None):
        if self.done.is_set():
            raise KeyboardInterrupt
        try:
            return self.messages.get(timeout=0.05)
        except queue.Empty:
            return None


def test_the_serve_loop_passes_the_start_frames_pair_and_its_model_flag(machine, monkeypatch):
    asked = []
    monkeypatch.setattr(cli, "run_prompt", lambda link, prompt, *a, **k: asked.append(k.get("choice")) or 0)
    monkeypatch.setattr(cli, "send_memory_state", lambda *a, **k: None)
    monkeypatch.setattr(cli, "decision_key_missing", lambda: None)
    link = ServedPlugin()
    args = types.SimpleNamespace(path=None, model="from-the-command-line", control=None)
    thread = threading.Thread(target=lambda: pytest.raises(KeyboardInterrupt, cli.cmd_serve, link, args), daemon=True)
    thread.start()
    for n, run in enumerate(({"kind": "goal", "goal": "Sell three crops", "agent": "codex", "model": GPT},
                             {"kind": "goal", "goal": "Sell three crops"}), 1):  # (an older plugin's: no pair)
        deadline = time.time() + 5
        while len(asked) < n and time.time() < deadline:
            link.messages.put({"type": "start", "run": run})  # (again while the last run is still ending)
            time.sleep(0.2)
    link.done.set()
    thread.join(5)
    assert asked == [{"agent": "codex", "model": GPT}, {}]
    # serve's --model is the model the picker starts on
    assert link.frames("account")[0]["run_choices"]["chosen"] == {"agent": "claude", "model": "from-the-command-line"}


def test_the_run_on_the_game_s_command_line_plays_as_before(machine, monkeypatch):
    """A game started with a run on its command line (CI, headless): no run box, so nothing it remembers."""
    asked = []
    monkeypatch.setattr(cli, "run_prompt", lambda link, prompt, *a, **k: asked.append(k.get("choice")) or 0)
    monkeypatch.setattr(cli, "send_memory_state", lambda *a, **k: None)
    monkeypatch.setattr(cli, "decision_key_missing", lambda: None)
    link = ServedPlugin()
    link.hello["run"] = {"kind": "goal", "goal": "Sell three crops", "agent": "codex", "model": GPT}
    thread = threading.Thread(target=lambda: pytest.raises(KeyboardInterrupt, cli.cmd_serve, link,
                                                           types.SimpleNamespace(path=None, model=None, control=None)),
                              daemon=True)
    thread.start()
    deadline = time.time() + 5
    while not asked and time.time() < deadline:
        time.sleep(0.02)
    link.done.set()
    thread.join(5)
    assert asked == [None]


def test_through_aura_the_list_is_the_one_model_that_plays(machine, monkeypatch):
    """Through Aura what plays is fixed (serve's --model, else AUTOPILOT_MODEL, else Autopilot's own): one item."""
    machine.prefs.write_text(json.dumps({"access": "aura"}))
    monkeypatch.setenv("AUTOPILOT_MODEL", "gpt-6.2-test")
    run_choice.started_with("deepseek-v4-pro")
    rc = account.state(Link())["run_choices"]
    assert rc == {"agents": [{"id": "claude", "label": "Claude Code",
                              "models": [{"id": "deepseek-v4-pro", "label": "DeepSeek V4 Pro"}]}],
                  "chosen": {"agent": "claude", "model": "deepseek-v4-pro"}}
    run_choice.started_with(None)
    assert account.state(Link())["run_choices"]["agents"][0]["models"] == [{"id": "gpt-6.2-test",
                                                                            "label": "gpt-6.2-test"}]


def test_with_no_key_only_claude_code_on_its_own_sign_in_is_offered(machine, monkeypatch):
    """With no Anthropic key Claude Code plays on the user's own Claude Code sign-in, as a run does today: offered
    when Claude Code can run here (claude_ready); every other agent needs a key."""
    machine.write(AUTOPILOT_AGENT="claude", TYPESAFE_API_KEY="dummy-decision-0001")  # (no Anthropic key)
    frame = account.state(Link())
    assert frame["mode"] == "own_keys" and frame["run_choices"] == {
        "agents": [{"id": "claude", "label": "Claude Code", "models": [{"id": OPUS, "label": "Claude Opus 5.5"}]}],
        "chosen": {"agent": "claude", "model": OPUS}}
    machine.ready(claude=False)
    assert account.state(Link())["run_choices"] == {"agents": [], "chosen": None}
    link = Link()
    account.handle(link, {"type": "save_preferences", "run_choice": {"agent": "claude", "model": OPUS}}, None)
    assert link.frames("preferences_saved")[0]["ok"] is False
    monkeypatch.setenv("ANTHROPIC_API_KEY", "dummy-anthropic-0002")  # (the environment's key counts too)
    machine.ready(claude=True)
    assert ids(account.state(Link())) == ["opencode", "claude"]


def test_a_key_removed_after_a_pick_falls_back_with_one_status_line(machine, played):
    link = Link()
    account.handle(link, {"type": "save_preferences", "run_choice": {"agent": "opencode", "model": OPUS}}, None)
    assert link.frames("preferences_saved")[0]["ok"] is True
    machine.write(AUTOPILOT_AGENT="claude", TYPESAFE_API_KEY="dummy-decision-0001")  # (the Anthropic key went)
    link = Link()
    cli.run_prompt(link, "Sell three crops", choice={})
    assert played == [{"agent": None, "model": None}]
    said = [f["text"] for f in link.frames("status") if "can't play" in f["text"]]
    assert len(said) == 1, link.sent


def test_a_start_frames_agent_is_read_as_the_save_reads_it(machine, played):
    """Spaces around the agent are dropped, as save_preferences drops them, and a refusal names no save field."""
    cli.run_prompt(Link(), "Sell three crops", choice={"agent": " claude "})
    assert played == [{"agent": "claude", "model": OPUS}]
    link = Link()
    cli.run_prompt(link, "Sell three crops", choice={"agent": "claude", "model": 7})
    said = [f["text"] for f in link.frames("status") if "can't play" in f["text"]]
    assert said and "run_choice" not in said[0]


def test_a_refusal_never_echoes_a_long_value_whole(machine):
    link = Link()
    account.handle(link, {"type": "save_preferences", "run_choice": {"agent": "x" * 200_000, "model": OPUS}}, None)
    assert len(link.frames("preferences_saved")[0]["message"]) < 300
    link = Link()
    account.handle(link, {"type": "save_preferences", "run_choice": {"agent": "claude", "model": "y" * 200_000}}, None)
    assert len(link.frames("preferences_saved")[0]["message"]) < 300


def test_every_default_model_has_a_label():
    from autopilot.agents.session import MODELS

    assert [m for m in MODELS.values() if m not in run_choice.MODEL_LABELS] == []


def test_through_aura_a_run_box_s_pair_never_reaches_aura_as_the_chat_s_model(machine, monkeypatch, tmp_path):
    """The serve loop, through a fake Aura: a start frame with the run box's pair (it names an agent) asks Aura for no
    model; a start frame with a model and no agent (Aura's own relay) asks for it, as before."""
    monkeypatch.setenv("AUTOPILOT_AURA_URL", "https://aura.test/")
    for k in aura.RUN_ENV:
        monkeypatch.delenv(k, raising=False)
    calls = []

    class FakeAura:
        def post(self, url, json=None, headers=None, timeout=None):
            calls.append((url, json))
            body = ({"run_id": "r_1", "token": "grt1.run-token", "expires_at": "", "finish": "https://aura.test/f",
                     "relay": {"anthropic": "https://aura.test/a", "typesafe": "https://aura.test/t"}}
                    if url.endswith("/api/autopilot/runs") else {"billed": True, "usd": 0.5})
            return types.SimpleNamespace(status_code=200, json=lambda: body, text="")

    monkeypatch.setattr(cli.aura.requests, "Session", FakeAura)
    monkeypatch.setattr(cli.codexmod, "MEMORY", str(tmp_path / "memory"))
    monkeypatch.setattr(cli, "prepare", lambda link, *a, **k: ("Farm", object()))
    monkeypatch.setattr(cli.runtime, "jev_client", lambda: None)
    monkeypatch.setattr(cli.agents, "select", lambda name=None: types.SimpleNamespace(
        implement=lambda *a, **k: {"outcome": "achieved", "summary": "", "evidence": []}))
    ended = []
    monkeypatch.setattr(cli, "send_memory_state", lambda *a, **k: ended.append(1))
    link = ServedPlugin()
    link.auth_token = "aura-session"
    thread = threading.Thread(target=lambda: pytest.raises(KeyboardInterrupt, cli.cmd_serve, link,
                                                           types.SimpleNamespace(path=None, model=None, control=None)),
                              daemon=True)
    thread.start()
    offered = account.state(link)["run_choices"]["chosen"]
    assert offered == {"agent": "claude", "model": OPUS}
    for run in ({"kind": "goal", "goal": "Sell three crops", **offered},  # (a run box's)
                {"kind": "goal", "goal": "Sell three crops", "model": "deepseek-v4-pro"},  # (Aura's relay's)
                {"kind": "goal", "goal": "Sell three crops", "agent": "", "model": "opus-5.5"}):  # (no agent named)
        before = len(ended)
        link.messages.put({"type": "start", "run": run})
        deadline = time.time() + 10
        while len(ended) == before and time.time() < deadline:
            time.sleep(0.02)
        time.sleep(0.2)  # (the run's thread ends after it)
    link.done.set()
    thread.join(5)
    starts = [body for url, body in calls if url.endswith("/api/autopilot/runs")]
    assert starts == [{"kind": "goal", "mode": "playtest", "project": "Farm", "project_key": "Farm"},
                      {"kind": "goal", "mode": "playtest", "project": "Farm", "project_key": "Farm",
                       "model": "deepseek-v4-pro"},
                      {"kind": "goal", "mode": "playtest", "project": "Farm", "project_key": "Farm",
                       "model": "opus-5.5"}]


def test_codex_s_own_key_counts_for_codex(machine):
    """Codex takes CODEX_API_KEY as well as OPENAI_API_KEY (agents/codex.py api_key)."""
    machine.write(AUTOPILOT_AGENT="codex", TYPESAFE_API_KEY="dummy-decision-0001", CODEX_API_KEY="dummy-codex-0001")
    frame = account.state(Link())
    assert ids(frame) == ["codex"] and frame["run_choices"]["chosen"] == {"agent": "codex", "model": GPT}


def test_a_refused_save_names_the_field(machine):
    link = Link()
    account.handle(link, {"type": "save_preferences", "run_choice": "claude"}, None)
    assert link.frames("preferences_saved")[0]["message"].startswith("run_choice: ")


def test_an_agent_without_a_label_is_shown_by_its_name(machine, monkeypatch):
    monkeypatch.setattr(run_choice, "AGENT_LABELS", {k: v for k, v in run_choice.AGENT_LABELS.items() if k != "claude"})
    agents = account.state(Link())["run_choices"]["agents"]
    assert [(a["id"], a["label"]) for a in agents] == [("opencode", "OpenCode"), ("claude", "claude")]

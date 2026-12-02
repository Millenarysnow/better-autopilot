"""The user's instructions for Autopilot (autopilot/instructions.py): the project's workflows/all.md, read and written
by the plugins' Settings box through the agent service (an `instructions` frame), shown in every briefing as "How to
play this game", never written by Autopilot's own agents, and kept with Aura like the rest of the project's memory."""

import asyncio
import json
import os
import types

import pytest
from test_aura_memory import Storage, read, write
from test_detectors import Plugin
from test_opencode import decide

from autopilot import aura_memory, bridge, cli, codex, instructions, memory, workflows
from autopilot.agents import claude_code as cc
from autopilot.agents import opencode
from autopilot.agents import session as sessionmod
from autopilot.agents.files import FileTools


@pytest.fixture
def mem(tmp_path, monkeypatch):
    monkeypatch.setattr(codex, "MEMORY", str(tmp_path / "mem"))
    return tmp_path / "mem"


# The file

def test_the_text_is_written_read_and_removed_when_empty(tmp_path):
    folder = str(tmp_path / "Game")
    assert instructions.read(folder) == ""
    assert instructions.path(folder) == os.path.join(folder, "workflows", "all.md")
    instructions.write(folder, "Pitfall: the door opens only with E held for 1 second.\n")
    assert instructions.read(folder) == "Pitfall: the door opens only with E held for 1 second."
    assert (tmp_path / "Game" / "workflows" / "all.md").read_text("utf-8").startswith("Pitfall")
    instructions.write(folder, "  \n ")  # (an empty box: no file, so the briefing has no part for it)
    assert not os.path.exists(instructions.path(folder)) and instructions.read(folder) == ""
    instructions.write(folder, "")  # (no file to remove: nothing happens)


def test_more_than_the_limit_is_refused_and_the_file_stays(tmp_path):
    folder = str(tmp_path / "Game")
    assert instructions.LIMIT == 8000
    instructions.write(folder, "keep")
    instructions.write(folder, "x" * instructions.LIMIT)  # (exactly the limit: taken)
    assert len(instructions.read(folder)) == instructions.LIMIT
    with pytest.raises(instructions.TooLong):
        instructions.write(folder, "y" * (instructions.LIMIT + 1))
    assert instructions.read(folder) == "x" * instructions.LIMIT


def test_a_write_that_fails_before_its_rename_leaves_the_old_file(tmp_path, monkeypatch):
    folder = str(tmp_path / "Game")
    instructions.write(folder, "old")

    def broken(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr(memory.os, "replace", broken)
    with pytest.raises(OSError):
        instructions.write(folder, "new")
    monkeypatch.undo()
    assert instructions.read(folder) == "old"
    assert [n for n in os.listdir(tmp_path / "Game" / "workflows")] == ["all.md"]  # (no temporary file left)


def test_the_folder_is_the_one_project_of_names(mem):
    # (the same rule as every run's memory: the name, then name-<8 digits> when the name's folder is another id's)
    (mem / "Game").mkdir(parents=True)
    (mem / "Game" / "project.json").write_text(json.dumps({"project_id": "other"}), "utf-8")
    link = Plugin([{"type": "instructions", "text": "Use the lift, not the stairs."}])
    link.hello = {"project": "Game", "project_id": "ABCDEF12-3456"}
    _serve(link)
    assert instructions.read(str(mem / "Game-abcdef12")) == "Use the lift, not the stairs."
    assert not (mem / "Game" / "workflows").exists()
    (answer,) = _answers(link)
    assert answer["path"] == instructions.path(str(mem / "Game-abcdef12"))


# The call

def _serve(link, monkeypatch=None):
    with pytest.raises(KeyboardInterrupt):
        cli.cmd_serve(link, types.SimpleNamespace(path=None, model=None))


def _answers(link):
    return [f for f in link.sent if f.get("type") == "instructions"]


@pytest.fixture
def quiet(monkeypatch):
    monkeypatch.setattr(cli.account, "send_state", lambda *a, **k: None)
    monkeypatch.setattr(cli.account, "SignIn", lambda link: None)


def test_the_agent_service_offers_the_call_in_its_welcome():
    # (a plugin shows the box only when the welcome's features say so; an older agent service's don't: "update
    # Autopilot" there, never an error)
    assert "instructions" in bridge.BRAIN_FEATURES


def test_the_plugin_reads_writes_and_clears_the_instructions(mem, quiet):
    folder = str(mem / "Game")
    link = Plugin([{"type": "instructions"},
                   {"type": "instructions", "text": "Pitfall: jump twice at the gap."},
                   {"type": "instructions"},
                   {"type": "instructions", "text": ""}])
    _serve(link)
    first, wrote, again, cleared = _answers(link)
    where = instructions.path(folder)
    assert first == {"type": "instructions", "ok": True, "text": "", "path": where, "limit": 8000}
    assert wrote == {"type": "instructions", "ok": True, "text": "Pitfall: jump twice at the gap.", "path": where,
                     "limit": 8000}
    assert again == wrote
    assert cleared == {"type": "instructions", "ok": True, "text": "", "path": where, "limit": 8000}
    assert not os.path.exists(where)


def test_too_long_or_not_text_is_refused_with_a_reason_and_the_file_kept(mem, quiet):
    folder = str(mem / "Game")
    instructions.write(folder, "keep this")
    link = Plugin([{"type": "instructions", "text": "z" * 8001},
                   {"type": "instructions", "text": 42}])
    _serve(link)
    long, odd = _answers(link)
    assert long["ok"] is False and "8,000" in long["message"] and long["text"] == "keep this"
    assert odd["ok"] is False and long["path"] == instructions.path(folder) and odd["text"] == "keep this"
    assert instructions.read(folder) == "keep this"


def test_a_write_that_fails_says_why(mem, quiet, monkeypatch):
    def broken(folder, text):
        raise OSError("read-only folder")

    monkeypatch.setattr(instructions, "write", broken)
    link = Plugin([{"type": "instructions", "text": "anything"}])
    _serve(link)
    (answer,) = _answers(link)
    assert answer["ok"] is False and "read-only folder" in answer["message"]


# The briefing

def test_the_briefing_shows_the_file_as_how_to_play_this_game(tmp_path):
    root = str(tmp_path)
    instructions.write(root, "- Always read the HUD after a death.")
    flow = workflows.text("goal", root)
    assert flow.startswith("## The workflow for this request") and "Always read the HUD" not in flow
    told = workflows.instructions(root)
    assert told.startswith("## How to play this game")
    assert "written by the user" in told.lower() and "never edit it" in told.lower()
    assert "workflows/all.md" in told and "Always read the HUD after a death." in told
    assert workflows.instructions(str(tmp_path / "none")) == ""


def test_every_kind_of_run_gets_it_in_its_briefing(tmp_path, monkeypatch):
    from test_autopilot import FakeLink

    from autopilot.kit.game import Game

    monkeypatch.setenv("AUTOPILOT_SANDBOX", "off")
    monkeypatch.setattr(codex, "MEMORY", str(tmp_path))
    instructions.write(os.path.join(str(tmp_path), "fake"), "Pitfall: the door opens only with E held.")
    for i, prompt in enumerate(("Open the crate and reach the roof", "Verify that the crate opens with E",
                                "Explore the game for bugs")):
        s = sessionmod.Session(Game(FakeLink()), "fake", prompt, f"r{i}")
        text = sessionmod.briefing(s)
        assert "## How to play this game" in text and "Pitfall: the door opens only with E held." in text, prompt
        flow = text.split("## The workflow for this request", 1)[1].split("\n## ", 1)[0]
        assert "Pitfall" not in flow, prompt  # (no longer under the workflow for the request)


# Autopilot's own agents never write it

GAME_FILES = ("workflows/all.md", "workflows/goal.md", "workflows/new.md")


def _game(tmp_path):
    root = tmp_path / "memory" / "Farm"
    (root / "runs" / "r1").mkdir(parents=True)
    instructions.write(str(root), "the user's words")
    return root


def test_autopilots_file_tools_refuse_the_users_instructions(tmp_path):
    root = _game(tmp_path)
    files = FileTools(str(root), "runs/r1", sessionmod.PACKAGE)
    assert "the user's words" in files.call("read_file", {"path": "workflows/all.md"})  # (read: yes)
    for path in GAME_FILES:
        assert files.call("write_file", {"path": path, "content": "x"}).startswith("Refused"), path
    assert files.call("edit_file", {"path": "workflows/all.md", "old": "user's", "new": "agent's"}).startswith(
        "Refused")
    assert instructions.read(str(root)) == "the user's words"


def test_claude_codes_guard_refuses_the_users_instructions(tmp_path):
    root = _game(tmp_path)
    session = types.SimpleNamespace(root=str(root), run_dir=str(root / "runs" / "r1"), run_rel="runs/r1",
                                    research_budget=600.0, research_over=lambda: False)
    (matcher,) = cc._guard(session)["PreToolUse"]

    def decision(name, args):
        data = {"hook_event_name": "PreToolUse", "tool_name": name, "tool_input": args}
        out = asyncio.run(matcher.hooks[0](data, "toolu_x", {}))
        return out.get("hookSpecificOutput", {}).get("permissionDecision", "allow")

    assert decision("Read", {"file_path": str(root / "workflows" / "all.md")}) == "allow"
    assert decision("Write", {"file_path": str(root / "runs" / "r1" / "harness.py"), "content": "x"}) == "allow"
    for rel in GAME_FILES:
        full = str(root / rel)
        assert decision("Write", {"file_path": full, "content": "x"}) == "deny", rel
        assert decision("Edit", {"file_path": full, "old_string": "a", "new_string": "b"}) == "deny", rel
        assert decision("Write", {"file_path": rel, "content": "x"}) == "deny", rel


def test_opencodes_rules_refuse_the_users_instructions(tmp_path):
    root = _game(tmp_path)
    rules = opencode.permissions(str(root), "runs/r1")
    full = os.path.realpath(str(root)).replace("\\", "/")
    assert decide(rules, "edit", "runs/r1/harness.py") == "allow"
    assert decide(rules, "read", "workflows/all.md") == "allow"
    for rel in GAME_FILES:
        assert decide(rules, "edit", rel) == "deny", rel
        assert decide(rules, "edit", f"{full}/{rel}") == "deny", rel


# Team sync (autopilot/aura_memory.py, unchanged): the file is synced; which edit wins

def test_team_sync_carries_the_instructions(tmp_path):
    assert aura_memory.is_synced("workflows/all.md")
    folder = str(tmp_path / "Game")
    instructions.write(folder, "words")
    write(folder, "project.json", "{}")
    assert "workflows/all.md" in aura_memory.synced_files(folder)
    assert "project.json" not in aura_memory.synced_files(folder)
    assert not aura_memory.is_learned("workflows/all.md")  # (so not merged by line, and kept by a Reset memory)


@pytest.fixture
def storage():
    s = Storage()
    yield s
    s.server.shutdown()


def test_an_edit_reaches_the_other_machine_at_its_next_run(storage, tmp_path):
    a, b = str(tmp_path / "one" / "Farm"), str(tmp_path / "two" / "Farm")
    instructions.write(a, "from a")
    storage.sync().save(a)  # (after a's run)
    storage.sync().restore(b)  # (before b's run)
    assert instructions.read(b) == "from a"


def test_both_machines_edit_it_the_first_saved_wins_and_the_other_is_kept_aside(storage, tmp_path):
    # Both changed it since they last agreed: the copy stored with Aura (the machine whose run saved first) is taken,
    # whichever edit was made later; the other machine's is moved to <memory>/.restore-backup/<project>/<time>/,
    # which nothing reads
    a, b = str(tmp_path / "one" / "Farm"), str(tmp_path / "two" / "Farm")
    instructions.write(a, "shared")
    storage.sync().save(a)
    storage.sync().restore(b)
    instructions.write(a, "edited on a")
    instructions.write(b, "edited on b, later")
    storage.sync().save(a)  # (a's run ends first)
    storage.sync().save(b)  # (b's run ends: its own edit is replaced by a's)
    assert instructions.read(a) == instructions.read(b) == "edited on a"
    assert storage.files["workflows/all.md"] == b"edited on a\n"
    backup = tmp_path / "two" / aura_memory.RESTORE_BACKUP / "Farm"
    (kept,) = [p for p in backup.rglob("all.md")]
    assert read(str(kept.parent.parent), "workflows/all.md") == "edited on b, later\n"


def test_the_users_own_agent_is_told_the_file_is_the_users():
    # (its own native file tools are outside Autopilot's control: it is told in words)
    from autopilot.agents import external

    assert "workflows/all.md" in external.EXTERNAL_TOOLS and "never change it" in external.EXTERNAL_TOOLS

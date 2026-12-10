import json
import os
import pathlib
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time

import pytest

from autopilot import uninstall

LISTING = uninstall.listing  # (the real one, before the fixture below replaces it)


@pytest.fixture(autouse=True)
def nothing_running(monkeypatch):
    """Stub process enumeration, termination and temporary folder access."""
    monkeypatch.setattr(uninstall, "listing", lambda: {})
    monkeypatch.setattr(uninstall, "end", lambda pid: pytest.fail(f"stopped {pid}"))
    monkeypatch.setattr(uninstall, "temporary_leftovers", lambda temp=None: [])


def settings(tmp_path):
    """A settings folder as an installed Autopilot leaves it."""
    folder = tmp_path / "Autopilot"
    (folder / "logs").mkdir(parents=True)
    (folder / "logs" / "agent-service-20261019-120000.log").write_text("log")
    for name, text in {"preferences.json": '{"onboarded": true}', "autopilot.env": "ANTHROPIC_API_KEY=an-0001\n",
                       "install.json": "{}", "agent-service.json": "{}", "brain.json": "{}",
                       "aura-brain.json": "{}"}.items():
        (folder / name).write_text(text)
    return folder


def local_run(folder, project, run_id):
    run = folder / "memory" / project / "runs" / run_id
    (run / "telemetry").mkdir(parents=True)
    (run / "telemetry" / "run.json").write_text(json.dumps({"run": run_id}), encoding="utf-8")
    (folder / "memory" / project / "notes.md").write_text("what it learned")
    return run


@pytest.mark.parametrize("keep_memory", [False, True])
def test_uninstall_only_handles_local_settings_logs_and_memory(tmp_path, monkeypatch, keep_memory):
    folder = settings(tmp_path)
    (folder / "logs" / "read-only.log").write_text("x")
    os.chmod(folder / "logs" / "read-only.log", stat.S_IREAD)
    run = local_run(folder, "Farm", "run-1")
    monkeypatch.setattr("socket.socket.connect", lambda *a, **k: pytest.fail("uninstall opened a connection"))
    said = []
    assert uninstall.uninstall(str(folder), keep_memory=keep_memory, say=said.append) == 0
    assert said[-1].startswith("Autopilot is removed from this computer.")
    assert run.exists() is keep_memory
    if keep_memory:
        assert sorted(os.listdir(folder)) == ["memory"]
    else:
        assert not folder.exists()


def plugin_project(tmp_path, folder, name, engine, made, data):
    """A game project memory/ says where it is, with the files its plugin left there (`data`) beside the game's own."""
    project = tmp_path / "Games" / name
    for rel in made + data:
        (project / rel).parent.mkdir(parents=True, exist_ok=True)
        (project / rel).write_text("x")
    remembered = project / made[0] if engine == "unreal" else project
    (folder / "memory" / name).mkdir(parents=True, exist_ok=True)
    (folder / "memory" / name / "project.json").write_text(json.dumps({"project": str(remembered), "engine": engine}))
    return project


def test_uninstall_removes_what_the_plugins_keep_in_each_project_with_the_memory(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "Roaming"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setattr(os.path, "expanduser", lambda p: str(tmp_path / "home") if p == "~" else p)
    folder = settings(tmp_path)
    unreal = plugin_project(tmp_path, folder, "Orchard", "unreal", ["Orchard.uproject", "Saved/Config/Editor.ini"],
                            ["Saved/Autopilot/Runs/1.json", "Saved/Playtest/20261019-120000/recording.mp4",
                             "Saved/AutopilotCodex/maps.txt", "Saved/Logs/AutopilotCodexExport.log",
                             "Saved/Logs/AutopilotCodexExport.progress"])
    unity = plugin_project(tmp_path, folder, "Harbor", "unity",
                           ["ProjectSettings/ProjectVersion.txt", "Logs/Editor.log",
                            "UserSettings/AutopilotPlaytest.json"],
                           ["Logs/Playtest/20261019-120000/result.json", "Library/AutopilotCodex/scripts.txt",
                            "Logs/AutopilotCodexExport.log", "UserSettings/AutopilotUsage.json",
                            "UserSettings/AutopilotRuns/20261019-120000.json"])
    godot = plugin_project(tmp_path, folder, "Meadow", "godot", ["project.godot", ".godot/editor/project_metadata.cfg"],
                           [".godot/autopilot_codex/summary.txt", ".godot/editor/autopilot_runs/20261019-120000.json",
                            ".godot/editor/autopilot_usage.json"])
    (godot / "project.godot").write_text('[application]\nconfig/name="Meadow Game"\n')
    user = uninstall.engines.get("godot").user_folder(str(godot))
    os.makedirs(os.path.join(user, "playtest", "20261019-120000"))
    os.makedirs(os.path.join(user, "keep-me"))
    said = []
    assert uninstall.uninstall(str(folder), exe=None, say=said.append) == 0
    left = sorted(p.relative_to(tmp_path / "Games").as_posix() for p in (tmp_path / "Games").rglob("*") if p.is_file())
    assert left == ["Harbor/Logs/Editor.log", "Harbor/ProjectSettings/ProjectVersion.txt",
                    "Harbor/UserSettings/AutopilotPlaytest.json", "Meadow/.godot/editor/project_metadata.cfg",
                    "Meadow/project.godot", "Orchard/Orchard.uproject", "Orchard/Saved/Config/Editor.ini"]
    assert sorted(os.listdir(user)) == ["keep-me"]
    assert any(line == f"Removed {unreal / 'Saved' / 'Playtest'}" for line in said)
    assert not (folder / "memory").exists() and unity.exists()


def test_claude_codes_logs_of_the_memorys_projects_go_with_it(tmp_path, monkeypatch):
    folder = settings(tmp_path)
    local_run(folder, "Orchard Walk", "20261019-120000")
    cache = pathlib.Path(tempfile.mkdtemp(prefix="cc"))  # (short: the folder names are a whole path, Windows' limit)
    monkeypatch.setattr(uninstall, "claude_cache", lambda: str(cache))
    named = re.sub(r"[^A-Za-z0-9]", "-", str(folder / "memory" / "Orchard Walk"))
    (cache / named / "mcp-logs-game").mkdir(parents=True)
    (cache / named / "mcp-logs-game" / "1.jsonl").write_text("{}")
    (cache / "C--Users-me-my-own-project").mkdir()  # (the user's own Claude Code use: never touched)
    said = []
    assert uninstall.uninstall(str(folder), exe=None, say=said.append) == 0
    assert sorted(os.listdir(cache)) == ["C--Users-me-my-own-project"]
    folder = settings(tmp_path)
    local_run(folder, "Orchard Walk", "20261019-120000")
    (cache / named).mkdir()
    said = []
    assert uninstall.uninstall(str(folder), keep_memory=True, exe=None, say=said.append) == 0
    assert (cache / named).exists(), "kept with the memory"
    assert f"Removed what is in {folder} but memory/ (kept)" in said
    shutil.rmtree(cache)


def test_keep_memory_keeps_what_the_plugins_keep_in_the_projects_too(tmp_path):
    folder = settings(tmp_path)
    project = plugin_project(tmp_path, folder, "Orchard", "unreal", ["Orchard.uproject"],
                             ["Saved/Autopilot/Runs/1.json"])
    assert uninstall.uninstall(str(folder), keep_memory=True, exe=None, say=lambda _: None) == 0
    assert (project / "Saved" / "Autopilot" / "Runs" / "1.json").exists()


def test_what_is_stopped_is_autopilots_never_this_process_or_what_started_it(tmp_path):
    folder = settings(tmp_path)
    (folder / "brain.json").write_text(json.dumps({"pid": 40, "url": "ws://127.0.0.1:1/v1/bridge"}))
    tool = os.path.join("C:", "uv", "tools", "autopilot")
    me, parent = os.getpid(), 7
    found = {
        me: (parent, f"{tool}/python autopilot uninstall"),  # (this process, run from the command)
        parent: (1, os.path.join("C:", "bin", "autopilot.exe") + " uninstall"),  # (its launcher)
        40: (1, "python -m autopilot serve --port 0"),  # (the agent service brain.json names)
        41: (1, f"{tool}/python autopilot serve --port 0 --exit-with 9"),  # (another editor's)
        42: (1, "C:/Aura/python -m autopilot serve"),  # (the Aura app's: in aura-brain.json, not brain.json)
        43: (41, f"{tool}/python autopilot serve --port 0 --exit-with 9"),  # (the Python 41 runs: ends with it)
    }
    places = [tool, os.path.join("C:", "bin", "autopilot.exe")]
    assert uninstall.to_stop(found, str(folder), places) == [40, 41]
    found[40] = (1, "notepad.exe")  # (brain.json's pid now another program's)
    assert uninstall.to_stop(found, str(folder), places) == [41]


def test_the_listing_has_this_process_and_what_started_it():
    found = LISTING()
    assert found[os.getpid()][0] == os.getppid() and "python" in found[os.getpid()][1].lower()
    assert uninstall.lineage(found)[:2] == [os.getpid(), os.getppid()]


def test_installed_reads_uvs_tools(monkeypatch):
    answers = {("tool", "list"): "autopilot v0.1.0\n- autopilot\nruff v0.9\n- ruff\n",
               ("tool", "dir"): "/home/me/.local/share/uv/tools\n", ("tool", "dir", "--bin"): "/home/me/.local/bin\n"}
    monkeypatch.setattr(uninstall, "_uv", lambda exe, *args: answers.get(args))
    tools = uninstall.installed("uv")
    assert list(tools) == ["autopilot"]
    assert tools["autopilot"][0] == os.path.join("/home/me/.local/share/uv/tools", "autopilot")


def set_aside_by_updates(tmp_path, monkeypatch, installed=False):
    """uv's folders as install.ps1's updates leave them: earlier environments in autopilot-previous (one with a path
    deeper than 260 characters, as OpenCode's packages go) and earlier commands beside the command, with a file of
    someone else's beside them. uv answers with these folders."""
    tools, bins = tmp_path / "uv" / "tools", tmp_path / "bin"
    tools.mkdir(parents=True)
    bins.mkdir()
    aside = tmp_path / "uv" / "autopilot-previous"
    deep = aside / "autopilot-20261112-092040" / "Lib" / "site-packages" / "autopilot" / "agents" / "opencode_host"
    for part in ("node_modules", "@ai-sdk", "openai-compatible", "node_modules", "@ai-sdk", "provider-utils",
                 "node_modules", "eventsource-parser", "dist", "stream-with-a-long-enough-name"):
        deep = deep / part
    long_dir = uninstall._long(str(deep))
    os.makedirs(long_dir)
    with open(os.path.join(long_dir, "index.js"), "w") as f:
        f.write("x")
    assert len(str(deep / "index.js")) > 260
    (aside / "autopilot-20261111-103634" / "Lib").mkdir(parents=True)
    (aside / "autopilot-20261111-103634" / "Lib" / "x.py").write_text("x")
    for name in ("autopilot.exe.20261112-092020.old", "autopilot.exe.20261111-103634.old", "uv.exe"):
        (bins / name).write_text("x")
    answers = {("tool", "list"): "autopilot v0.1.0\n- autopilot\n" if installed else "",
               ("tool", "dir"): f"{tools}\n", ("tool", "dir", "--bin"): f"{bins}\n"}
    monkeypatch.setattr(uninstall, "_uv", lambda exe, *args: answers.get(args))
    return aside, bins


def test_uninstall_removes_what_updates_set_aside_long_paths_too(tmp_path, monkeypatch):
    folder = settings(tmp_path)
    aside, bins = set_aside_by_updates(tmp_path, monkeypatch)
    said = []
    assert uninstall.uninstall(str(folder), exe="uv", say=said.append) == 0
    assert not os.path.lexists(uninstall._long(str(aside))), "the environments set aside are gone"
    assert sorted(os.listdir(bins)) == ["uv.exe"], "the commands set aside are gone, someone else's file stays"
    assert any(line.startswith(f"Removed {aside} ") for line in said), said
    assert said[-1].startswith("Autopilot is removed from this computer.")


def test_what_updates_set_aside_is_in_what_uninstalling_would_remove_even_with_autopilot_gone(tmp_path, monkeypatch):
    folder = tmp_path / "no-settings"
    aside, bins = set_aside_by_updates(tmp_path, monkeypatch, installed=False)
    lines, tools = uninstall.plan(str(folder), "uv")
    assert tools == {}
    assert lines == ["Copies of the autopilot command earlier updates set aside (" + ", ".join(
        [str(aside), str(bins / "autopilot.exe.20261111-103634.old"), str(bins / "autopilot.exe.20261112-092020.old")])
        + ")"]


def test_without_anything_set_aside_uninstalling_names_none(tmp_path, monkeypatch):
    answers = {("tool", "list"): "", ("tool", "dir"): f"{tmp_path / 'uv' / 'tools'}\n",
               ("tool", "dir", "--bin"): f"{tmp_path / 'bin'}\n"}
    monkeypatch.setattr(uninstall, "_uv", lambda exe, *args: answers.get(args))
    assert uninstall.set_aside("uv") == [] and uninstall.plan(str(tmp_path / "none"), "uv") == ([], {})


@pytest.mark.skipif(sys.platform != "win32", reason="a file open on Windows can't be removed")
def test_a_copy_set_aside_a_program_still_has_open_is_named_and_the_rest_goes(tmp_path, monkeypatch):
    folder = settings(tmp_path)
    aside, bins = set_aside_by_updates(tmp_path, monkeypatch)
    held = aside / "autopilot-20261111-103634" / "Lib" / "x.py"
    said = []
    with open(held, "rb"):  # (as Python opens a file: it can't be deleted while open)
        assert uninstall.uninstall(str(folder), exe="uv", say=said.append) == uninstall.KEPT
    assert os.path.exists(held) and not os.path.lexists(uninstall._long(str(aside / "autopilot-20261112-092040")))
    assert sorted(os.listdir(bins)) == ["uv.exe"]
    assert f"Couldn't remove all of {aside} (in use: a program still runs from it)" in said
    assert str(aside) in said[-1] and said[-1].startswith("Autopilot is removed from this computer, but for:")


def test_main_asks_first_and_removes_nothing_without_an_answer(tmp_path, monkeypatch, capsys):
    folder = settings(tmp_path)
    monkeypatch.setattr(uninstall, "settings_folder", lambda: str(folder))
    monkeypatch.setattr(uninstall, "uv", lambda: None)
    monkeypatch.setattr(sys, "stdin", None)
    cwd = os.getcwd()
    try:
        args = type("Args", (), {"yes": False, "keep_memory": False, "log": None})()
        assert uninstall.main(args) == 1
    finally:
        os.chdir(cwd)
    assert (folder / "autopilot.env").exists() and "--yes" in capsys.readouterr().out


def test_the_commands_removal_after_this_has_ended_compiles():
    compile(uninstall.WAIT, "wait", "exec")


@pytest.mark.skipif(sys.platform != "win32", reason="the removal waits for this process only on Windows")
def test_the_commands_removal_waits_for_the_processes_then_uninstalls(tmp_path):
    marker, log = tmp_path / "uninstalled.txt", tmp_path / "uninstall.log"
    fake_uv = tmp_path / "uv.bat"
    fake_uv.write_text(f'@echo %* > "{marker}"\r\n')
    sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(2)"])
    started = time.time()
    subprocess.run([sys.executable, "-I", "-c", uninstall.WAIT, str(fake_uv), str(sleeper.pid), "autopilot",
                    str(log), "30"], check=True, timeout=60)
    assert time.time() - started >= 1.0 and sleeper.poll() is not None
    assert marker.read_text().split() == ["tool", "uninstall", "autopilot"]
    assert "Removed the autopilot command" in log.read_text()

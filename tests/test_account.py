"""Local account frames and editor settings."""

import json
import os
import types

import pytest

from autopilot import account, memory


class Link:
    def __init__(self, loopback=True):
        self.loopback = loopback
        self.sent = []

    def send(self, frame):
        self.sent.append(frame)


def test_account_reports_local_config_and_masks_keys(monkeypatch, write_jev):
    for provider in account.SETUP_PROVIDERS:
        for name in account.llm_keys(provider):
            monkeypatch.delenv(name, raising=False)
    assert account.state()["mode"] == "none"
    missing = account.state()
    assert missing["mode"] == "none"
    assert missing["jev"]["configured"] is False and missing["jev"]["api_key"] is None
    assert str(account._preferences_path()) in missing["jev"]["error"]
    assert "jev" in missing["jev"]["error"]

    raw = write_jev(provider="Lab Jev", base_url="https://jev.test/v1/", headers={"X-Team-Token": "sensitive"})
    frame = account.state()
    assert set(frame) == {"type", "mode", "coding_agent", "llm_provider", "keys", "jev", "run_choices"}
    assert frame["mode"] == "own_keys"
    assert frame["jev"] == {
        "configured": True, "provider": "Lab Jev", "base_url": "https://jev.test/v1",
        "model": "jev-test", "timeout": 1.5, "api_key": "••••1234", "error": "",
    }
    assert frame["keys"] == {"decision": "••••1234", "llm": None}
    assert raw["api_key"] not in str(frame) and "sensitive" not in str(frame)


def test_invalid_jev_keeps_non_secret_values_and_does_not_claim_readiness(monkeypatch, own_preferences, tmp_path):
    own_preferences.write_text(json.dumps({"jev": {"provider": "Lab", "base_url": "https://jev.test",
                                                    "model": "", "timeout": 8,
                                                    "api_key": "private-secret-1234"}}), encoding="utf-8")
    user_env = tmp_path / "autopilot.env"
    user_env.write_text("ANTHROPIC_API_KEY=llm-key-1234\n", encoding="utf-8")
    frame = account.state()
    assert frame["mode"] == "none"
    assert frame["jev"] == {"provider": "Lab", "base_url": "https://jev.test", "model": "", "timeout": 8,
                            "configured": False, "api_key": None,
                            "error": f"{own_preferences}: jev.model must be a non-empty string"}
    assert frame["keys"]["llm"] == "••••1234"
    assert "private-secret-1234" not in str(frame)


def test_removed_account_frames_are_left_unhandled():
    link = Link()
    for kind in ("start", "aura_sign_in", "aura_sign_in_cancel", "aura_sign_out", "bill"):
        assert not account.handle(link, {"type": kind})
    assert link.sent == []


def test_setup_persists_local_config_preserves_unknown_fields_and_keeps_existing_key(own_preferences):
    own_preferences.write_text(json.dumps({"research_agent": False, "jev": {
        "base_url": "http://old.test", "model": "old", "api_key": "old-key-1234",
        "headers": {"X-Tenant": "local"}, "timeout": 7, "future_option": True,
    }}), encoding="utf-8")
    link = Link()
    assert account.handle(link, {"type": "save_setup", "coding_agent": "opencode", "llm_provider": "openrouter",
                                 "jev": {"provider": "custom", "base_url": "http://new.test///",
                                         "api_key": "", "model": "new-model"},
                                 "keys": {"llm": "llm-secret-5678"}})
    assert link.sent[0] == {"type": "setup_saved", "ok": True}
    assert account.preferences() == {
        "version": 1, "onboarded": True, "research_agent": False,
        "jev": {"provider": "custom", "base_url": "http://new.test", "api_key": "old-key-1234",
                "model": "new-model", "headers": {"X-Tenant": "local"}, "timeout": 7, "future_option": True},
    }
    assert account.user_settings() == {"AUTOPILOT_AGENT": "opencode", "AUTOPILOT_OPENCODE_PROVIDER": "openrouter",
                                       "OPENROUTER_API_KEY": "llm-secret-5678"}
    assert link.sent[1]["keys"] == {"decision": "••••1234", "llm": "••••5678"}


@pytest.mark.parametrize(("override", "field"), [
    ({"api_key": ""}, "jev.api_key"),
    ({"api_key": "invalid key"}, "jev.api_key"),
    ({"base_url": "https://"}, "jev.base_url"),
    ({"model": ""}, "jev.model"),
    ({"timeout": False}, "jev.timeout"),
    ({"headers": {"X-Tenant": 42}}, "jev.headers"),
])
def test_invalid_setup_reports_the_field_and_leaves_both_files_untouched(own_preferences, tmp_path, override, field):
    env = tmp_path / "autopilot.env"
    env.write_text("AUTOPILOT_AGENT=codex\n", encoding="utf-8")
    before = b'{"unknown": true}'
    own_preferences.write_bytes(before)
    jev = {"base_url": "https://jev.test", "model": "jev-test", "api_key": "valid-key", **override}
    link = Link()
    assert account.handle(link, {"type": "save_setup", "coding_agent": "claude", "jev": jev})
    reply = link.sent[0]
    assert reply["ok"] is False and str(own_preferences) in reply["message"] and field in reply["message"]
    assert env.read_text(encoding="utf-8") == "AUTOPILOT_AGENT=codex\n"
    assert own_preferences.read_bytes() == before


@pytest.mark.parametrize("existing_env", [False, True])
def test_setup_restores_env_when_preferences_replacement_fails(monkeypatch, own_preferences, tmp_path, existing_env):
    env = tmp_path / "autopilot.env"
    before = b"# User settings\r\nAUTOPILOT_AGENT=codex\r\n"
    if existing_env:
        env.write_bytes(before)
    own_preferences.write_text("{}", encoding="utf-8")
    replace = os.replace

    def fail_preferences(src, dst):
        if str(dst) == str(own_preferences):
            raise OSError("cannot replace preferences.json")
        return replace(src, dst)

    monkeypatch.setattr(memory.os, "replace", fail_preferences)
    ok, why = account.save_setup({"jev": {"base_url": "https://jev.test", "api_key": "key", "model": "model"}})
    assert not ok and "cannot replace preferences.json" in why
    assert own_preferences.read_text(encoding="utf-8") == "{}"
    assert (env.read_bytes() if env.exists() else None) == (before if existing_env else None)
    assert list(tmp_path.glob("*.autopilot-tmp")) == []


def test_preferences_can_update_only_jev_and_rejects_retired_share_field(write_jev):
    old = write_jev()
    link = Link()
    assert account.handle(link, {"type": "save_preferences", "jev": {"timeout": 4, "headers": {"X-Tenant": "local"}}})
    assert link.sent[0] == {"type": "preferences_saved", "ok": True}
    expected = {**old, "timeout": 4, "headers": {"X-Tenant": "local"}}
    assert account.preferences() == {"jev": expected}
    link.sent.clear()
    assert account.handle(link, {"type": "save_preferences", "jev": {"model": "ignored"}, "share": True})
    assert link.sent[0]["ok"] is False and "share" in link.sent[0]["message"]
    assert account.preferences() == {"jev": expected}


def test_next_run_reads_saved_llm_settings_and_removes_deleted_entries(monkeypatch, tmp_path):
    env = tmp_path / "autopilot.env"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "original-key")
    monkeypatch.delenv("AUTOPILOT_TIMEOUT", raising=False)
    env.write_text("ANTHROPIC_API_KEY=first-key\nAUTOPILOT_TIMEOUT=300\n", encoding="utf-8")
    account.load_user_settings()
    assert os.environ["ANTHROPIC_API_KEY"] == "first-key"
    env.write_text("ANTHROPIC_API_KEY=next-key\n", encoding="utf-8")
    account.load_user_settings()
    assert os.environ["ANTHROPIC_API_KEY"] == "next-key" and "AUTOPILOT_TIMEOUT" not in os.environ
    env.write_text("", encoding="utf-8")
    account.load_user_settings()
    assert "ANTHROPIC_API_KEY" not in os.environ


def test_a_downloads_settings_replace_what_an_earlier_download_wrote(tmp_path):
    """Installed settings replace previous defaults and preserve later user edits."""
    user_env, carried, none = tmp_path / "autopilot.env", tmp_path / "settings.env", str(tmp_path / "none.env")
    user_env.write_text("AUTOPILOT_TIMEOUT=600\nANTHROPIC_API_KEY=an-key-0001\n")
    carried.write_text("AUTOPILOT_TIMEOUT=900\n")
    account.apply_download_settings(str(carried))
    assert user_env.read_text() == "ANTHROPIC_API_KEY=an-key-0001\nAUTOPILOT_TIMEOUT=900\n"
    account.apply_download_settings(str(carried))  # (installed again: the same)
    assert user_env.read_text() == "ANTHROPIC_API_KEY=an-key-0001\nAUTOPILOT_TIMEOUT=900\n"
    account.apply_download_settings(none)
    assert user_env.read_text() == "ANTHROPIC_API_KEY=an-key-0001\n"
    assert not (tmp_path / account.DOWNLOAD_SETTINGS).exists()
    account.apply_download_settings(str(carried))
    user_env.write_text("AUTOPILOT_TIMEOUT=1500\n")  # (changed by hand since: kept)
    account.apply_download_settings(none)
    assert user_env.read_text() == "AUTOPILOT_TIMEOUT=1500\n"


def test_the_llm_key_told_is_the_picked_providers(monkeypatch, tmp_path, write_jev):
    write_jev(api_key="decision-0001")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    user_env = tmp_path / "autopilot.env"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "an-from-the-editors-environment")
    user_env.write_text("ANTHROPIC_API_KEY=an-key-0002\n")
    s = account.state()
    assert s["llm_provider"] == "anthropic" and s["keys"] == {"decision": "••••0001", "llm": "••••0002"}
    user_env.write_text("ANTHROPIC_API_KEY=an-key-0002\n"
                        "AUTOPILOT_OPENCODE_PROVIDER=openai\nOPENAI_API_KEY=sk-proj-key-0003\n")
    s = account.state()
    assert s["llm_provider"] == "openai" and s["keys"] == {"decision": "••••0001", "llm": "••••0003"}
    user_env.write_text("AUTOPILOT_OPENCODE_PROVIDER=openai\n")  # (no OpenAI key: none told, not Anthropic's)
    assert account.state()["keys"]["llm"] is None


def test_the_coding_agent_decides_the_llm_provider(tmp_path):
    """Claude Code runs on Anthropic's keys and Codex on OpenAI's, whatever OpenCode's provider says; OpenCode on the
    one picked for it. The frame tells both, and the key of that provider."""
    user_env = tmp_path / "autopilot.env"
    keys = "ANTHROPIC_API_KEY=an-key-0001\nOPENAI_API_KEY=sk-key-0002\nOPENROUTER_API_KEY=or-key-0003\n"
    for agent, provider, llm in (("claude", "anthropic", "••••0001"), ("codex", "openai", "••••0002"),
                                 ("opencode", "openrouter", "••••0003")):
        user_env.write_text(f"AUTOPILOT_AGENT={agent}\nAUTOPILOT_OPENCODE_PROVIDER=openrouter\n" + keys)
        s = account.state()
        assert (s["coding_agent"], s["llm_provider"], s["keys"]["llm"]) == (agent, provider, llm)
    user_env.write_text("AUTOPILOT_AGENT=nonsense\n")  # (an agent there is no such: the default's)
    assert account.state()["coding_agent"] == "opencode"


def test_a_start_frame_without_an_agent_or_model_plays_as_before(monkeypatch, tmp_path):
    """Nothing remembered and no agent or model in the start frame: the setup's agent (AUTOPILOT_AGENT) and serve's
    --model, as before."""
    from autopilot import cli

    monkeypatch.setattr(cli.codexmod, "MEMORY", str(tmp_path / "memory"))
    monkeypatch.setattr(cli, "prepare", lambda link, *a, **k: ("Farm", object()))
    monkeypatch.setattr(cli.runtime, "jev_client", lambda: None)
    played = []

    def select(name=None):
        return types.SimpleNamespace(implement=lambda *a, model=None, **k: played.append((name, model)) or {
            "outcome": "achieved", "summary": "", "evidence": []})

    monkeypatch.setattr(cli.agents, "select", select)
    link = Link()
    link.hello = {"project": "Farm"}
    link.status = lambda text: None
    for choice in ({}, None):  # (the serve loop's start frame, and every other caller of run_prompt)
        assert cli.run_prompt(link, "Sell three crops", model="the-model-flag", choice=choice) == 0
    assert played == [(None, "the-model-flag")] * 2

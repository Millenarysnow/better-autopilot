"""Decision provider configuration shared by the editor, CLI and runtime."""

import json
import types

import pytest
import typesafe_sdk

from autopilot import account, cli, runtime, sandbox


@pytest.mark.parametrize(("contents", "field"), [
    (None, "jev"),
    ("{invalid", "jev"),
    ('["not an object"]', "jev"),
    ("{}", "jev"),
    ('{"jev": null}', "jev"),
    ('{"jev": []}', "jev"),
])
def test_missing_or_unreadable_configuration_never_uses_sdk_defaults(
    own_preferences, monkeypatch, contents, field
):
    monkeypatch.setenv("TYPESAFE_API_KEY", "old-env-key")
    monkeypatch.setenv("TYPESAFE_BASE_URL", "https://old-env.test")
    monkeypatch.setenv("TYPESAFE_DEFAULT_MODEL", "old-env-model")
    if contents is not None:
        own_preferences.write_text(contents, encoding="utf-8")
    monkeypatch.setattr(typesafe_sdk, "TypeSafeClient", lambda **kwargs: pytest.fail("SDK client constructed"))
    with pytest.raises(account.JevConfigError) as error:
        runtime.jev_client(warm=False)
    assert str(error.value).startswith(f"{own_preferences}: {field} ")
    assert account.state()["jev"]["configured"] is False


@pytest.mark.parametrize(("field", "value"), [
    ("base_url", None), ("base_url", ""), ("base_url", 1), ("base_url", "jev.test"),
    ("base_url", "ftp://jev.test"), ("base_url", "https:///missing-host"), ("base_url", "http://[invalid"),
    ("api_key", None), ("api_key", ""), ("api_key", []), ("api_key", " leading"),
    ("api_key", "in\ternal"), ("api_key", 'with"quote'), ("api_key", "with'quote"),
    ("api_key", "with#tag"), ("api_key", "unicodé"),
    ("model", None), ("model", ""), ("model", " \t "), ("model", 12),
    ("provider", None), ("provider", 123),
    ("timeout", True), ("timeout", 0), ("timeout", -1), ("timeout", "1.5"),
    ("timeout", float("nan")), ("timeout", float("inf")), ("timeout", 10**350),
    ("headers", None), ("headers", []), ("headers", {"X-Tenant": 2}),
    ("headers", {"X-Tenant": "newline\ninjection"}), ("headers", {"X-Tenant": "unicodé"}),
])
def test_invalid_fields_report_file_and_field(own_preferences, write_jev, field, value):
    write_jev(**{field: value})
    with pytest.raises(account.JevConfigError) as error:
        runtime.jev_client(warm=False)
    assert str(error.value).startswith(f"{own_preferences}: jev.{field} ")


@pytest.mark.parametrize("field", ["base_url", "api_key", "model"])
def test_each_required_field_can_be_missing(own_preferences, write_jev, field):
    jev = write_jev()
    del jev[field]
    own_preferences.write_text(json.dumps({"jev": jev}), encoding="utf-8")
    with pytest.raises(account.JevConfigError) as error:
        runtime.jev_client(warm=False)
    assert str(error.value).startswith(f"{own_preferences}: jev.{field} ")


def test_client_passes_custom_settings_and_ignores_legacy_sdk_environment(monkeypatch, write_jev):
    headers = {"X-Tenant": "game-test", "X-Route": "decision"}
    write_jev(base_url=" https://custom.test/v2/// ", provider="custom", timeout=8, headers=headers)
    monkeypatch.setenv("TYPESAFE_API_KEY", "old-env-key")
    monkeypatch.setenv("TYPESAFE_BASE_URL", "https://old-env.test")
    monkeypatch.setenv("TYPESAFE_DEFAULT_MODEL", "old-env-model")
    captured = {}

    def sdk_client(**kwargs):
        captured.update(kwargs)
        return types.SimpleNamespace()

    monkeypatch.setattr(typesafe_sdk, "TypeSafeClient", sdk_client)
    client = runtime.jev_client(warm=False)
    http = captured.pop("http_client")
    try:
        assert http.timeout.read == 8
        assert client.autopilot_timeout == 8
        assert captured == dict(
            api_key="test-decision-1234", base_url="https://custom.test/v2", model="jev-test",
            timeout=8, headers=headers, compression=False,
            retry=runtime.RetryPolicy(max_retries=1, backoff_initial=0.05, timeout=8),
        )
    finally:
        http.close()


def test_client_uses_only_the_documented_optional_defaults(write_jev):
    write_jev()
    config = account.jev_settings()
    assert config["provider"] == "" and config["headers"] == {} and config["timeout"] == runtime.JEV_TIMEOUT == 1.5
    with runtime.jev_client(warm=False) as client:
        assert client._config.default_model == "jev-test"
        assert client._config.timeout == 1.5


def test_sandbox_remote_jev_uses_configured_timeout_for_ipc():
    class Link:
        def _ask(self, message, timeout):
            assert message["type"] == "jev"
            assert timeout == 25
            return {"ok": True, "result": {"choices": {}, "nouls": {}, "scores": {}}}

    client = types.SimpleNamespace(autopilot_timeout=8)
    remote = sandbox.RemoteJev(Link(), timeout=client.autopilot_timeout)
    remote.system_one({}, {})
    assert remote.timeout == 8


def test_model_environment_variable_cannot_override_or_supply_required_model(monkeypatch, own_preferences, write_jev):
    jev = write_jev(model="explicit-version")
    monkeypatch.setenv("AUTOPILOT_JEV_MODEL", "override")
    with runtime.jev_client(warm=False) as client:
        assert client._config.default_model == "explicit-version"
    assert account.preferences()["jev"]["model"] == "explicit-version"
    del jev["model"]
    own_preferences.write_text(json.dumps({"jev": jev}), encoding="utf-8")
    with pytest.raises(account.JevConfigError) as error:
        account.jev_settings()
    assert str(own_preferences) in str(error.value) and "jev.model" in str(error.value)
    write_jev(model="")
    with pytest.raises(account.JevConfigError, match=r"jev\.model"):
        runtime.jev_client(warm=False)
    write_jev(base_url="")
    with pytest.raises(account.JevConfigError, match=r"jev\.base_url"):
        runtime.jev_client(warm=False)


def test_classifier_reports_config_errors_instead_of_falling_back_to_prompt_words(no_jev_kinds, own_preferences):
    with pytest.raises(account.JevConfigError) as error:
        no_jev_kinds("Verify the gate opens")
    assert str(error.value).startswith(f"{own_preferences}: jev ")


@pytest.mark.parametrize("args", [
    ["serve", "--aura"], ["play", "Win", "--aura"], ["run", "harness.py", "--aura"],
    ["regress", "--aura"], ["login"], ["logout"],
])
def test_retired_cli_options_are_rejected(args):
    with pytest.raises(SystemExit) as error:
        cli.parser().parse_args(args)
    assert error.value.code == 2

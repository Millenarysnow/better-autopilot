## Dock-facing local account and Jev configuration checks. Run by units.py.
extends SceneTree

const Prefs = preload("res://addons/autopilot/lib/prefs.gd")
const Model = preload("res://addons/autopilot/ui/model.gd")
const SettingsPage = preload("res://addons/autopilot/ui/settings_page.gd")
const SetupPage = preload("res://addons/autopilot/ui/setup_page.gd")

var failures := 0
var checks := 0


func _initialize() -> void:
	var saved := Prefs.load_preferences()
	var current := Prefs.jev(saved)
	_check("missing settings expose empty Jev values", current == Prefs.JEV_DEFAULTS, current)
	var configured := {"provider": "test-provider", "base_url": "https://jev.example/v1/", "model": "jev-test",
		"api_key": "test-secret-key"}
	_check("Jev setup validates the required fields", Prefs.validate_jev(configured) == "")
	_check("Jev setup rejects non-HTTP endpoints", Prefs.validate_jev({"provider": "test", "base_url": "ftp://jev.example",
		"model": "m", "api_key": "secret-key"}) != "")
	_check("Jev setup rejects a missing model", Prefs.validate_jev({"base_url": "https://jev.example", "model": "",
		"api_key": "secret-key"}) != "")
	_check("Jev setup requires a key when no saved key exists", Prefs.validate_jev({"base_url": "https://jev.example",
		"model": "m", "api_key": ""}) != "")
	var frame := {"type": "account", "mode": "own_keys", "coding_agent": "opencode", "llm_provider": "openai",
		"keys": {"decision": "••••3456", "llm": "••••7890"}, "jev": {"configured": true,
		"provider": "test-provider", "base_url": "https://jev.example/v1", "model": "jev-test", "api_key": "••••3456"},
		"run_choices": {"agents": [{"id": "opencode", "label": "OpenCode", "models": [{"id": "jev-agent", "label": "Jev Agent"}]}],
			"chosen": {"agent": "opencode", "model": "jev-agent"}}}
	var view := SettingsPage.account_view(frame, {"text": "Agent service: running"}, configured)
	_check("account view reads local Jev status", view.jev.configured and view.jev.model == "jev-test", view)
	_check("account view parses Coding Agent and LLM provider", view.coding_agent == "opencode" and view.llm_provider == "openai", view)
	_check("account view retains masked key labels", view.keys.decision == "••••3456" and view.keys.llm == "••••7890", view)
	var choices := Model.run_choices_of(frame)
	_check("account model choices include the local coding-agent model", choices.offered and choices.items.size() == 1
		and choices.items[0].model == "jev-agent" and choices.chosen.agent == "opencode", choices)
	var settings := SettingsPage.new()
	settings.show_data([], "", view, {}, true, true, true)
	_check("settings page builds account, usage and project controls", settings.get_child_count() > 0 and is_instance_valid(settings.instructions_box))
	var setup := SetupPage.new()
	setup.open()
	_check("setup page starts with local Jev and BYOK fields", setup.step == 1 and is_instance_valid(setup._base_url)
		and is_instance_valid(setup._jev_key) and is_instance_valid(setup._llm_key))
	setup._base_url.text = "ftp://invalid.example"
	setup._model.text = "test-model"
	setup._jev_key.text = "test-secret-key"
	setup._save_configuration()
	_check("invalid setup URL keeps setup on configuration step", setup.step == 1 and setup._message_text.contains("Base URL"), setup._message_text)
	setup._base_url.text = "https://jev.example/v1"
	setup._save_configuration()
	_check("valid setup advances to local agent service", setup.step == 2 and setup._jev.base_url == "https://jev.example/v1", setup._jev)
	var empty_view := SettingsPage.account_view({"type": "account", "mode": "none", "jev": {"configured": false}}, {}, {})
	_check("unconfigured account view prompts for Jev setup", not empty_view.jev.configured and empty_view.mode == "none", empty_view)
	settings.free()
	setup.free()
	print("%d checks passed" % checks)
	quit(1 if failures else 0)


func _check(name: String, ok: bool, detail = null) -> void:
	checks += 1
	if ok:
		print("PASS: " + name)
		return
	failures += 1
	printerr("FAIL: %s — %s" % [name, str(detail)])

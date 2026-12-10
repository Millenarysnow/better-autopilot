## Local account configuration, run usage, project instructions, and agent-service settings.
@tool
extends ScrollContainer

signal back
signal research_toggled(on: bool)
signal detectors_toggled(on: bool)
signal account_action(action: String)
signal setup_saved(frame: Dictionary)
signal remove_asked(keep_memory: bool)
signal brief_changed(text: String)
signal policy_log_toggled(on: bool)
signal instructions_changed(text: String)
signal instructions_typed(text: String)

const HT = preload("autopilot_theme.gd")
const Prefs = preload("../lib/prefs.gd")
const Usage = preload("usage.gd")

const DETECTORS_OLDER := "Update Autopilot to control bug detectors."
const INSTRUCTIONS_TEXT := ("How to play this game: pitfalls to avoid, the steps needed to do basic things. Autopilot's "
	+ "agent runs (verify, goal, explore) follow them; play, run and regress don't. Autopilot never edits them. Kept "
	+ "for this project by the agent service (its workflows/all.md); saved when you leave the box.")
const INSTRUCTIONS_AWAY := "Connect to the agent service to edit these instructions."
const INSTRUCTIONS_UNSAVED := "Not saved yet: leave the box to save."
const INSTRUCTIONS_OLDER := "Update Autopilot to edit these instructions here: the agent service in use is older than this plugin."
var instructions_box: TextEdit
var _root: VBoxContainer
var _jevs := {}
var _coding_agent := "opencode"
var _llm_provider := "anthropic"
var _llm_key := ""
var _design_brief := ""
var _show_policy_log := true
var _research := true
var _detectors := true
var _account: Dictionary = {}
var _service: Dictionary = {}
var _runs: Array = []
var _keep_memory := true
var _confirm_uninstall := false
var _instructions := {"known": false, "text": "", "path": "", "limit": 8000, "message": ""}


static func research_shown(choice) -> bool:
	return choice if typeof(choice) == TYPE_BOOL else true


static func account_view(frame: Dictionary, service: Dictionary, jev: Dictionary) -> Dictionary:
	return {"mode": str(frame.get("mode", "none")), "coding_agent": str(frame.get("coding_agent", "opencode")),
		"llm_provider": str(frame.get("llm_provider", "anthropic")), "keys": frame.get("keys", {}),
		"jev": frame.get("jev", {"configured": false}), "service": service, "preferences": jev}


func _init() -> void:
	horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	vertical_scroll_mode = ScrollContainer.SCROLL_MODE_RESERVE
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	size_flags_horizontal = Control.SIZE_EXPAND_FILL


func show_data(entries: Array, note: String, account: Dictionary, runs: Dictionary, research: bool,
		detectors: bool, detectors_live: bool, detectors_older := false) -> void:
	_runs = entries
	_account = account
	_service = account.get("service", {})
	_jevs = account.get("preferences", {})
	_design_brief = str(runs.get("design_brief", ""))
	_show_policy_log = runs.get("show_policy_log", true) == true
	_research = research
	_detectors = detectors
	_build(note, detectors_live, detectors_older)


func show_detectors(on: bool, live: bool, older := false) -> void:
	_detectors = on
	_build("", live, older)


func show_instructions(state: Dictionary) -> void:
	_instructions = state.duplicate(true)
	if is_instance_valid(instructions_box) and not instructions_box.has_focus():
		instructions_box.text = str(state.get("text", ""))


func _build(note: String, detectors_live := true, detectors_older := false) -> void:
	for child in get_children():
		remove_child(child)
		child.queue_free()
	_root = VBoxContainer.new()
	_root.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_root.add_theme_constant_override("separation", HT.px(12))
	add_child(_root)
	_root.add_child(_button("Back", "AutopilotQuiet", func(): back.emit()))
	_root.add_child(_account_card())
	_root.add_child(_service_card())
	_root.add_child(_usage_card(note))
	_root.add_child(_research_card())
	_root.add_child(_detectors_card(detectors_live, detectors_older))
	_root.add_child(_project_card())
	_root.add_child(_instructions_card())
	_root.add_child(_remove_card())


func _account_card() -> Control:
	var card := _card()
	var body := _card_body(card)
	body.add_child(_label("Local account", "AutopilotTitle", HT.TEXT))
	var jev: Dictionary = _account.get("jev", {})
	var configured: bool = jev.get("configured", false) == true
	body.add_child(_label("Jev configured" if configured else "Jev needs configuration", "AutopilotBody",
		HT.SUCCESS if configured else HT.AMBER))
	if not configured and str(jev.get("error", "")) != "":
		body.add_child(_label(str(jev.error), "AutopilotMonoDim", HT.RED))
	var provider := _text_field(body, "Jev Provider", str(_jevs.get("provider", "")), false)
	var base_url := _text_field(body, "Jev Base URL", str(_jevs.get("base_url", "")), false)
	var model := _text_field(body, "Jev Model", str(_jevs.get("model", "")), false)
	var api_key := _text_field(body, "Jev API Key · blank keeps the saved key", "", true)
	var agent := _picker(body, "Coding Agent", Prefs.AGENTS, Prefs.AGENT_NAMES, str(_account.get("coding_agent", _coding_agent)))
	var llm_provider := _picker(body, "LLM Provider", Prefs.LLM_PROVIDERS, Prefs.LLM_NAMES,
		str(_account.get("llm_provider", _llm_provider)))
	var llm_key := _text_field(body, "LLM API Key · blank keeps the saved key", "", true)
	var masked_keys: Dictionary = _account.get("keys", {})
	var jev_account: Dictionary = _account.get("jev", {})
	body.add_child(_label("Saved key masks · Jev %s · LLM %s" % [
		str(jev_account.get("api_key", "not configured")) if jev_account.get("api_key") != null else "not configured",
		str(masked_keys.get("llm", "not configured")) if masked_keys.get("llm") != null else "not configured"],
		"AutopilotSmall", HT.MUTED))
	var llm_picker := llm_provider
	agent.item_selected.connect(func(index: int) -> void:
		var picked: String = Prefs.AGENTS[index]
		if picked == "claude":
			llm_picker.select(Prefs.LLM_PROVIDERS.find("anthropic"))
		elif picked == "codex":
			llm_picker.select(Prefs.LLM_PROVIDERS.find("openai"))
		llm_picker.disabled = picked != "opencode")
	llm_provider.disabled = str(_account.get("coding_agent", "opencode")) != "opencode"
	var status := _label("", "AutopilotMonoDim", HT.RED)
	status.visible = false
	var save := _button("Save local settings", "Button", func():
		var jev_values := {"provider": provider.text.strip_edges(), "base_url": base_url.text.strip_edges(),
			"model": model.text.strip_edges(), "api_key": api_key.text.strip_edges()}
		var validation := Prefs.validate_jev(jev_values, _jevs)
		if validation != "":
			status.text = validation
			status.visible = true
			return
		var selected_agent: String = Prefs.AGENTS[agent.selected]
		var selected_provider: String = Prefs.LLM_PROVIDERS[llm_provider.selected]
		var frame := {"coding_agent": selected_agent, "llm_provider": selected_provider,
			"jev": jev_values, "keys": {"llm": llm_key.text.strip_edges()}}
		setup_saved.emit(frame))
	body.add_child(save)
	body.add_child(status)
	return card


func _service_card() -> Control:
	var card := _card()
	var body := _card_body(card)
	body.add_child(_label("Agent service", "AutopilotTitle", HT.TEXT))
	var line: Dictionary = _account.get("service", {})
	body.add_child(_label(str(line.get("text", "Agent service: not running")), "AutopilotBody", HT.MUTED))
	if str(line.get("url", "")) != "":
		body.add_child(_label(str(line.url), "AutopilotMonoDim", HT.MUTED))
	var action := str(line.get("action", ""))
	if action == "install":
		body.add_child(_button("Install agent service", "Button", func(): account_action.emit("install")))
	elif action == "open_log":
		body.add_child(_button("Open service log", "Button", func(): account_action.emit("open_log")))
	return card


func _usage_card(note: String) -> Control:
	var card := _card()
	var body := _card_body(card)
	body.add_child(_label("Model usage", "AutopilotTitle", HT.TEXT))
	if note != "": body.add_child(_label(note, "AutopilotBody", HT.AMBER))
	if _runs.is_empty():
		body.add_child(_label("No usage recorded yet.", "AutopilotBody", HT.MUTED))
		return card
	for record in _runs:
		var models: Array = record.get("usage", []) if typeof(record) == TYPE_DICTIONARY else []
		var totals := Usage.total([models])
		body.add_child(_label("%s · %s" % [str(record.get("started_unix", "")), str(record.get("prompt", ""))],
			"AutopilotBody", HT.TEXT))
		for model_row in totals:
			body.add_child(_label("%s · %s · %s in / %s out" % [Usage.label(model_row), Usage.compact(int(model_row.calls)),
				Usage.compact(int(model_row.input)), Usage.compact(int(model_row.output))], "AutopilotSmall", HT.MUTED))
	return card


func _research_card() -> Control:
	var card := _card()
	var body := _card_body(card)
	var toggle := CheckBox.new()
	toggle.text = "Research agent"
	toggle.button_pressed = _research
	toggle.toggled.connect(func(on: bool): research_toggled.emit(on))
	body.add_child(toggle)
	return card


func _detectors_card(live: bool, older: bool) -> Control:
	var card := _card()
	var body := _card_body(card)
	var toggle := CheckBox.new()
	toggle.text = "Bug detectors"
	toggle.button_pressed = _detectors
	toggle.disabled = not live or older
	toggle.toggled.connect(func(on: bool): detectors_toggled.emit(on))
	body.add_child(toggle)
	if older:
		body.add_child(_label(DETECTORS_OLDER, "AutopilotSmall", HT.MUTED))
	return card


func _project_card() -> Control:
	var card := _card()
	var body := _card_body(card)
	body.add_child(_label("Project settings", "AutopilotTitle", HT.TEXT))
	var brief := TextEdit.new()
	brief.text = _design_brief
	brief.custom_minimum_size.y = HT.px(70)
	brief.text_changed.connect(func(): brief_changed.emit(brief.text))
	body.add_child(brief)
	var policy := CheckBox.new()
	policy.text = "Show Policy Log"
	policy.button_pressed = _show_policy_log
	policy.toggled.connect(func(on: bool): policy_log_toggled.emit(on))
	body.add_child(policy)
	return card


func _instructions_card() -> Control:
	var card := _card()
	var body := _card_body(card)
	body.add_child(_label("Instructions for Autopilot", "AutopilotTitle", HT.TEXT))
	body.add_child(_label(INSTRUCTIONS_TEXT, "AutopilotSmall", HT.MUTED))
	instructions_box = TextEdit.new()
	instructions_box.text = str(_instructions.get("text", ""))
	instructions_box.custom_minimum_size.y = HT.px(120)
	instructions_box.editable = _instructions.get("live", false) == true
	instructions_box.text_changed.connect(func(): instructions_typed.emit(instructions_box.text))
	body.add_child(instructions_box)
	var save := _button("Save instructions", "Button", func(): instructions_changed.emit(instructions_box.text))
	save.disabled = not instructions_box.editable
	body.add_child(save)
	if _instructions.get("older", false) == true:
		body.add_child(_label(INSTRUCTIONS_OLDER, "AutopilotSmall", HT.AMBER))
	elif _instructions.get("connected", false) != true:
		body.add_child(_label(INSTRUCTIONS_AWAY, "AutopilotSmall", HT.AMBER))
	elif str(_instructions.get("message", "")) != "":
		body.add_child(_label(str(_instructions.message), "AutopilotSmall", HT.AMBER))
	elif _instructions.get("draft", null) != null:
		body.add_child(_label(INSTRUCTIONS_UNSAVED, "AutopilotSmall", HT.AMBER))
	return card


func _remove_card() -> Control:
	var card := _card()
	var body := _card_body(card)
	if _confirm_uninstall:
		body.add_child(_label("Uninstall the local agent service and settings?", "AutopilotTitle", HT.TEXT))
		var keep := CheckBox.new()
		keep.text = "Keep project memory"
		keep.button_pressed = _keep_memory
		keep.toggled.connect(func(on: bool): _keep_memory = on)
		body.add_child(keep)
		body.add_child(_button("Confirm uninstall", "AutopilotDanger", func(): remove_asked.emit(_keep_memory)))
		body.add_child(_button("Cancel", "AutopilotQuiet", func():
			_confirm_uninstall = false
			_build("", true)))
	else:
		body.add_child(_button("Set up again", "AutopilotQuiet", func(): account_action.emit("setup")))
		body.add_child(_button("Uninstall Autopilot", "AutopilotDanger", func():
			_confirm_uninstall = true
			_build("", true)))
	return card


func _text_field(parent: Control, caption: String, value: String, secret: bool) -> LineEdit:
	var field := LineEdit.new()
	field.theme_type_variation = "AutopilotMonoField"
	field.text = value
	field.secret = secret
	field.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	field.custom_minimum_size.y = HT.px(28)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", HT.px(4))
	box.add_child(_label(caption, "AutopilotCaps", HT.MUTED))
	box.add_child(field)
	parent.add_child(box)
	return field


func _picker(parent: Control, caption: String, values: Array, names: Dictionary, selected: String) -> OptionButton:
	var picker := OptionButton.new()
	for value in values: picker.add_item(str(names.get(value, value)))
	picker.select(maxi(0, values.find(selected)))
	picker.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", HT.px(4))
	box.add_child(_label(caption, "AutopilotCaps", HT.MUTED))
	box.add_child(picker)
	parent.add_child(box)
	return picker


func _card() -> PanelContainer:
	var card := PanelContainer.new()
	card.theme_type_variation = "AutopilotCard"
	var body := VBoxContainer.new()
	card.add_theme_constant_override("separation", HT.px(8))
	body.add_theme_constant_override("separation", HT.px(8))
	card.add_child(body)
	return card


func _card_body(card: PanelContainer) -> VBoxContainer:
	return card.get_child(0) as VBoxContainer


func _label(text: String, variation: String, color: Color) -> Label:
	var label := Label.new()
	label.theme_type_variation = variation
	label.text = text
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.add_theme_color_override("font_color", color)
	return label


func _button(text: String, variation: String, action: Callable) -> Button:
	var button := Button.new()
	button.text = text
	button.theme_type_variation = variation
	button.pressed.connect(action)
	return button

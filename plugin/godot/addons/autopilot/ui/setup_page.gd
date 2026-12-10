## Local first-run configuration for Jev, a coding agent, and the local agent service.
@tool
extends ScrollContainer

signal finished(jev: Dictionary, coding_agent: String, llm_provider: String, llm_key: String)

const HT = preload("autopilot_theme.gd")
const Prefs = preload("../lib/prefs.gd")

const MAX_WIDTH := 600.0
var host
var step := 1
var _column: VBoxContainer
var _provider: LineEdit
var _base_url: LineEdit
var _model: LineEdit
var _jev_key: LineEdit
var _agent: OptionButton
var _llm_provider: OptionButton
var _llm_key: LineEdit
var _message: Label
var _jev := {"provider": "", "base_url": "", "model": "", "api_key": ""}
var _agent_id := "opencode"
var _llm_provider_id := "anthropic"
var _coding_key := ""
var _message_text := ""
var _jev_error := ""
var _last_service_state := ""
var _refresh_elapsed := 0.0


func _init() -> void:
	horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	vertical_scroll_mode = ScrollContainer.SCROLL_MODE_RESERVE
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	size_flags_horizontal = Control.SIZE_EXPAND_FILL


func open() -> void:
	var prefs := Prefs.load_preferences()
	_jev = Prefs.jev(prefs)
	_jev.api_key = ""
	_agent_id = Prefs.saved_coding_agent()
	_llm_provider_id = Prefs.saved_llm_provider()
	_coding_key = ""
	_message_text = ""
	_provider = null
	_base_url = null
	_model = null
	_jev_key = null
	_agent = null
	_llm_provider = null
	_llm_key = null
	step = 1
	refresh()


func set_jev_error(error: String) -> void:
	_jev_error = error
	if is_instance_valid(_column):
		refresh()


func set_error(message: String) -> void:
	_message_text = message
	refresh(true)


func refresh(force := false) -> void:
	if step == 4 and host and host.memory_now() == "some":
		host.close_setup()
		return
	var state := str(host.service.state) if host and host.service else ""
	if host and host.bridge:
		state += ":%s" % host.bridge.is_connected_to_brain()
	if not force and _column != null and state == _last_service_state and _message_text == "":
		return
	_last_service_state = state
	_build()


func first_run() -> void:
	step = 4
	refresh(true)


func _process(delta: float) -> void:
	_refresh_elapsed += delta
	if _refresh_elapsed >= 0.25:
		_refresh_elapsed = 0.0
		refresh()


func _build() -> void:
	if is_instance_valid(_provider): _jev.provider = _provider.text.strip_edges()
	if is_instance_valid(_base_url): _jev.base_url = _base_url.text.strip_edges()
	if is_instance_valid(_model): _jev.model = _model.text.strip_edges()
	if is_instance_valid(_jev_key): _jev.api_key = _jev_key.text.strip_edges()
	if is_instance_valid(_agent): _agent_id = Prefs.AGENTS[_agent.selected]
	if is_instance_valid(_llm_provider): _llm_provider_id = Prefs.LLM_PROVIDERS[_llm_provider.selected]
	if is_instance_valid(_llm_key): _coding_key = _llm_key.text.strip_edges()
	for child in get_children():
		remove_child(child)
		child.queue_free()
	_provider = null
	_base_url = null
	_model = null
	_jev_key = null
	_agent = null
	_llm_provider = null
	_llm_key = null
	var panel := PanelContainer.new()
	panel.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var style := StyleBoxFlat.new()
	style.bg_color = HT.GROUND
	style.content_margin_left = HT.px(20)
	style.content_margin_top = HT.px(24)
	style.content_margin_right = HT.px(20)
	style.content_margin_bottom = HT.px(20)
	panel.add_theme_stylebox_override("panel", style)
	add_child(panel)
	_column = VBoxContainer.new()
	_column.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_column.add_theme_constant_override("separation", HT.px(14))
	panel.add_child(_column)
	_column.add_child(_label("AUTOPILOT SETUP", "AutopilotCaps", HT.MUTED))
	match step:
		1: _build_configuration()
		2: _build_service()
		3: _build_recap()
		_: _build_first_run()
	if _message_text != "":
		_message = _label(_message_text, "AutopilotMonoDim", HT.RED)
		_column.add_child(_message)


func _build_configuration() -> void:
	_column.add_child(_label("Configure local models", "AutopilotTitle", HT.TEXT))
	_column.add_child(_label("Jev powers decisions. Your coding agent uses its own provider key.", "AutopilotBody", HT.MUTED))
	_provider = _text_field("Jev Provider", str(_jev.get("provider", "")), false)
	_base_url = _text_field("Jev Base URL", str(_jev.get("base_url", "")), false)
	_model = _text_field("Jev Model", str(_jev.get("model", "")), false)
	_jev_key = _text_field("Jev API Key · blank keeps the saved key", str(_jev.get("api_key", "")), true)
	if _jev_error != "":
		_column.add_child(_label(_jev_error, "AutopilotMonoDim", HT.RED))
	_agent = _picker("Coding Agent", Prefs.AGENTS, Prefs.AGENT_NAMES, _agent_id)
	_llm_provider = _picker("LLM Provider", Prefs.LLM_PROVIDERS, Prefs.LLM_NAMES, _llm_provider_id)
	_llm_key = _text_field("LLM API Key · blank keeps the saved key", _coding_key, true)
	_agent.item_selected.connect(func(index: int) -> void:
		_agent_id = Prefs.AGENTS[index]
		if _agent_id == "claude": _llm_provider_id = "anthropic"
		if _agent_id == "codex": _llm_provider_id = "openai"
		if is_instance_valid(_llm_provider):
			_llm_provider.select(Prefs.LLM_PROVIDERS.find(_llm_provider_id))
			_llm_provider.disabled = _agent_id != "opencode")
	_llm_provider.item_selected.connect(func(index: int) -> void:
		_llm_provider_id = Prefs.LLM_PROVIDERS[index])
	_llm_provider.disabled = _agent_id != "opencode"
	_column.add_child(_button("Continue", "AutopilotPrimary", func(): _save_configuration()))


func _save_configuration() -> void:
	_jev = {"provider": _provider.text.strip_edges(), "base_url": _base_url.text.strip_edges(),
		"model": _model.text.strip_edges(), "api_key": _jev_key.text.strip_edges()}
	_agent_id = Prefs.AGENTS[_agent.selected]
	_llm_provider_id = Prefs.LLM_PROVIDERS[_llm_provider.selected]
	_coding_key = _llm_key.text.strip_edges()
	var validation := Prefs.validate_jev(_jev, Prefs.jev(Prefs.load_preferences()))
	if validation != "":
		set_error(validation)
		return
	_message_text = ""
	step = 2
	if host:
		host.prepare_service()
	refresh(true)


func _build_service() -> void:
	_column.add_child(_label("Agent service", "AutopilotTitle", HT.TEXT))
	var service = host.service if host else null
	var state := str(service.state) if service else ""
	var message := "Start the local agent service with autopilot serve."
	if state == "ready": message = "Agent service is ready."
	elif state == "starting": message = "Starting the agent service…"
	elif state == "installing": message = "Installing the agent service…"
	elif state in ["failed", "stopped", "install_failed"]: message = str(service.message)
	_column.add_child(_label(message, "AutopilotBody", HT.MUTED))
	if service and state == "not_installed" and service.has_installer():
		_column.add_child(_button("Install agent service", "Button", func(): host.install_service()))
	elif state in ["failed", "stopped", "install_failed"]:
		_column.add_child(_button("Try again", "Button", func(): host.retry_service()))
	var connected: bool = host != null and host.bridge != null and host.bridge.is_connected_to_brain()
	var next := _button("Continue", "AutopilotPrimary", func():
		step = 3
		_message_text = ""
		refresh(true))
	next.disabled = not connected
	_column.add_child(next)
	_column.add_child(_button("Back", "AutopilotQuiet", func():
		step = 1
		_message_text = ""
		refresh(true)))


func _build_recap() -> void:
	_column.add_child(_label("Setup summary", "AutopilotTitle", HT.TEXT))
	_column.add_child(_label("%s · %s" % [_agent_id, _llm_provider_id], "AutopilotBody", HT.MUTED))
	_column.add_child(_label("%s · %s" % [_jev.provider, _jev.model], "AutopilotBody", HT.MUTED))
	var known: bool = host != null and host.memory_now() == "some"
	_column.add_child(_button("Finish" if known else "Next", "AutopilotPrimary", func():
		_message_text = ""
		finished.emit(_jev, _agent_id, _llm_provider_id, _coding_key)))
	_column.add_child(_button("Back", "AutopilotQuiet", func():
		step = 2
		refresh(true)))


func _build_first_run() -> void:
	_column.add_child(_label("Explore this game", "AutopilotTitle", HT.TEXT))
	_column.add_child(_label("An exploration can help Autopilot learn the project.", "AutopilotBody", HT.MUTED))
	_column.add_child(_button("Explore and finish", "AutopilotPrimary", func():
		var minutes := int(host._meta("explore_minutes", 10)) if host else 10
		host.explore_from_setup(minutes)))
	_column.add_child(_button("Skip and finish", "AutopilotQuiet", func(): host.close_setup()))


func _text_field(caption: String, value: String, secret: bool) -> LineEdit:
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
	_column.add_child(box)
	return field


func _picker(caption: String, values: Array, names: Dictionary, selected: String) -> OptionButton:
	var picker := OptionButton.new()
	for value in values:
		picker.add_item(str(names.get(value, value)))
	picker.select(maxi(0, values.find(selected)))
	picker.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", HT.px(4))
	box.add_child(_label(caption, "AutopilotCaps", HT.MUTED))
	box.add_child(picker)
	_column.add_child(box)
	return picker


func _label(text: String, variation: String, color: Color) -> Label:
	var label := Label.new()
	label.theme_type_variation = variation
	label.text = text
	label.add_theme_color_override("font_color", color)
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	return label


func _button(text: String, variation: String, action: Callable) -> Button:
	var button := Button.new()
	button.text = text
	button.theme_type_variation = variation
	button.pressed.connect(action)
	return button

--!strict
-- Local account configuration and per-project settings for the dock.
local Settings = require(script.Parent.Settings)
local T = require(script.Parent.Theme)

local C = T.C
local SettingsPage = {}
local MAX_WIDTH = 640
local AGENT_NAMES = { claude = "Claude Code", codex = "Codex", opencode = "OpenCode" }
local LLM_NAMES = { anthropic = "Anthropic", openai = "OpenAI", opencode = "OpenCode Zen", openrouter = "OpenRouter",
	deepseek = "DeepSeek", google = "Gemini" }
local DETECTORS = "During gameplay, Autopilot watches for potential bugs and reports them. You can enable/disable this "
	.. "per-project."
local DETECTORS_OLDER = "The agent service in use is older than this plugin and can't turn them off."
local RESEARCH = "Enabling the research agent allows Autopilot to achieve more difficult goals with fewer attempts, but at a higher cost."
local BRIEF_TEXT = "How the game is meant to work, including its design and rules. Explorations report what differs from it as a bug. Sent with every run."
local INSTRUCTIONS_TEXT = "How to play this game: pitfalls to avoid, the steps needed to do basic things. Autopilot's "
	.. "agent runs (verify, goal, explore) follow them; play, run and regress don't. Autopilot never edits them. Kept "
	.. "for this project by the agent service (its workflows/all.md); saved when you leave the box."
local INSTRUCTIONS_AWAY = "Connect to the agent service to edit these instructions."
local INSTRUCTIONS_UNSAVED = "Not saved yet: leave the box to save."
local INSTRUCTIONS_OLDER = "Update Autopilot to edit these instructions here: the agent service in use is older than "
	.. "this plugin."
local POLICY_TEXT = "Show each step the agent took in the game, including its action and what changed."

local function settingCard(parent: Instance, title: string, subtitle: string): Frame
	local card = T.plate(parent, { gap = 6, name = title })
	T.label(card, title, "caps", { wrap = false })
	T.label(card, subtitle, "small")
	return card
end

local function serviceLine(d: any, parent: Instance)
	local row = T.row(parent, 8, true)
	if d.editor:connected() then
		T.dot(row, C.success)
		T.label(row, "Local agent service", "small", { wrap = false })
		T.label(row, tostring(d.editor.link.url), "monoDim", { wrap = false })
	else
		T.dot(row, C.muted)
		T.label(row, "Run " .. d.SERVE_COMMAND .. " in a terminal", "small", { wrap = false, color = C.muted })
	end
end

local function accountCard(d: any, parent: Instance)
	local account = d.editor.account or {}
	local jev = if type(account.jev) == "table" then account.jev else {}
	local keys = if type(account.keys) == "table" then account.keys else {}
	local card = T.plate(parent, { name = "LocalConfiguration" })
	local heading = T.row(card, 8, true)
	T.label(heading, "Local configuration", "caps", { wrap = false, fill = true })
	T.tag(heading, if jev.configured == true then "Configured" else "Not set up",
		if jev.configured == true then "mut" else "warn")
	if jev.configured == true then
		T.label(card, "Jev provider", "small")
		T.label(card, tostring(jev.provider or ""), "mono")
		T.label(card, "Base URL", "small")
		T.label(card, tostring(jev.base_url or ""), "mono")
		T.label(card, "Model", "small")
		T.label(card, tostring(jev.model or ""), "mono")
		T.label(card, "Jev API key", "small")
		T.label(card, tostring(jev.api_key or "Not configured"), "mono")
	else
		T.label(card, "Jev is not configured on the local agent service.", "small")
		if type(jev.error) == "string" and jev.error ~= "" then
			T.label(card, jev.error, "mono")
		end
	end
	T.label(card, "Coding agent", "small")
	T.label(card, AGENT_NAMES[tostring(account.coding_agent or "")] or tostring(account.coding_agent or ""), "mono")
	T.label(card, "LLM provider and key", "small")
	T.label(card, string.format("%s · %s", LLM_NAMES[tostring(account.llm_provider or "")] or tostring(account.llm_provider or ""),
		tostring(keys.llm or "Not configured")), "mono")
	serviceLine(d, card)
	local row = T.row(card, 6, true)
	T.button(row, "Rerun setup", "default", function() d:openSetup() end, true)
end

function SettingsPage.render(d: any, frame: Frame)
	if T.focused and T.focused:IsDescendantOf(frame) then
		if not d.settingsDirty then
			d.settingsDirty = true
			local box = T.focused :: TextBox
			box.FocusLost:Once(function()
				task.defer(function()
					if d.settingsDirty and d.page == "settings" then SettingsPage.render(d, frame) end
				end)
			end)
		end
		return
	end
	d.settingsDirty = false
	local keep = if frame:FindFirstChild("Scroll") then (frame:FindFirstChild("Scroll") :: ScrollingFrame).CanvasPosition else nil
	T.clear(frame)
	if frame:FindFirstChildOfClass("UIListLayout") == nil then T.list(frame, 0) end
	local _, header = T.bar(frame, { pad = { 16, 12, 16, 12 }, horizontal = true, name = "Head" })
	T.label(header, "Settings", "title", { wrap = false, fill = true })
	T.button(header, "Back to runs", "quiet", function() d.settingsOpen = false; d:render() end, true)
	local scroll = T.scroll(frame, "Scroll")
	scroll.Size = UDim2.new(1, 0, 0, 0)
	T.fill(scroll)
	T.list(scroll, 0)
	local v = T.column(scroll, MAX_WIDTH, { 20, 18, 20, 18 }, 12)
	accountCard(d, v)
	local chosen = Settings.get(d.plugin, "research")
	local research = if type(chosen) == "boolean" then chosen else true
	local rc = settingCard(v, "Research agent", RESEARCH .. " Applies from the next run.")
	T.switch(rc, research, "Research agent on", "Research agent off", function()
		Settings.set(d.plugin, "research", not research)
		d.editor:helloChanged()
		research = not research
	end, { disabled = d.mirror })
	local dc = settingCard(v, "Bug detectors", DETECTORS)
	local fixedOn = d.editor:detectorsFixedOn()
	T.switch(dc, fixedOn or d.editor.detectors ~= false, "Bug detectors on", "Bug detectors off", function(on)
		if d.editor:detectorsFixedOn() then
			d.editor:status(DETECTORS_OLDER)
		elseif d.editor:setDetectors(on) then
			return
		end
		SettingsPage.render(d, frame) -- (not sent: the switch shows the setting as it is)
	end, { disabled = d.mirror or not d.editor:connected() or fixedOn })
	if fixedOn then
		T.label(dc, DETECTORS_OLDER, "small")
	end
	local bc = settingCard(v, "Design brief", BRIEF_TEXT)
	local brief = T.input(bc, { multiline = true, height = 84, name = "DesignBrief", placeholder = "Optional",
		text = Settings.get(d.plugin, "design_brief") or "" })
	brief.TextEditable = not d.mirror
	brief:GetPropertyChangedSignal("Text"):Connect(function() Settings.set(d.plugin, "design_brief", brief.Text) end)
	local ed = d.editor
	local instructions = ed.instructions
	local ic = settingCard(v, "Instructions for Autopilot", INSTRUCTIONS_TEXT)
	local box = T.input(ic, { multiline = true, height = 120, name = "AutopilotInstructions",
		placeholder = "Optional", text = ed.instructionsDraft or instructions.text })
	local older = ed:instructionsOlder()
	box.TextEditable = not d.mirror and ed:connected() and not older and instructions.known
	box:GetPropertyChangedSignal("Text"):Connect(function() if box.TextEditable then ed:typedInstructions(box.Text) end end)
	box.FocusLost:Connect(function() if box.TextEditable then ed:setInstructions(box.Text) end end)
	if older then
		T.label(ic, INSTRUCTIONS_OLDER, "small")
	elseif not ed:connected() then
		T.label(ic, INSTRUCTIONS_AWAY, "small")
	elseif instructions.message then
		T.label(ic, "Not saved: " .. instructions.message, "small")
	elseif ed.instructionsDraft ~= nil then
		T.label(ic, INSTRUCTIONS_UNSAVED, "small")
	elseif instructions.path ~= "" then
		T.label(ic, "Saved in " .. instructions.path, "small")
	end
	local policy = Settings.get(d.plugin, "show_policy_log") ~= false
	local pc = settingCard(v, "Show Policy Log", POLICY_TEXT)
	T.switch(pc, policy, "Policy log shown", "Policy log hidden", function()
		Settings.set(d.plugin, "show_policy_log", not policy)
		d.editor:helloChanged()
		policy = not policy
	end, { disabled = d.mirror })
	local ac = settingCard(v, "Autopilot in Claude Code & Codex",
		"One-time CLI setup through your Claude or ChatGPT subscription.")
	for _, command in ipairs({ "autopilot connect claude", "autopilot connect codex" }) do
		T.selectable(ac, command, { height = 28, color = C.text })
	end
	if keep then task.defer(function() scroll.CanvasPosition = keep end) end
end

return SettingsPage

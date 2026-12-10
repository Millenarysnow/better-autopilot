--!strict
-- Local first-run setup. The agent service owns all files and receives these values in save_setup.
local T = require(script.Parent.Theme)

local C = T.C
local SetupPage = {}
local MAX_WIDTH = 640
local AGENTS = { opencode = true, claude = true, codex = true }
local PROVIDERS = { anthropic = true, openai = true, opencode = true, openrouter = true, deepseek = true, google = true }

function SetupPage.open(d: any)
	local account = d.editor.account or {}
	local jev = if type(account.jev) == "table" then account.jev else {}
	d.setup = { provider = tostring(jev.provider or ""), baseUrl = tostring(jev.base_url or ""),
		model = tostring(jev.model or ""), apiKey = "", agent = tostring(account.coding_agent or "opencode"),
		llmProvider = tostring(account.llm_provider or "anthropic"), llmKey = "", message = "" }
end

local function field(parent: Instance, caption: string, value: string, placeholder: string, update: (string) -> ())
	local group = T.col(parent, 5)
	T.label(group, caption, "caps", { wrap = false })
	local input = T.input(group, { mono = true, text = value, placeholder = placeholder, name = caption })
	input:GetPropertyChangedSignal("Text"):Connect(function()
		update(input.Text)
	end)
	return input
end

local function save(d: any)
	local s = d.setup
	local provider = string.gsub(s.provider, "^%s*(.-)%s*$", "%1")
	local baseUrl = string.gsub(s.baseUrl, "^%s*(.-)%s*$", "%1")
	local model = string.gsub(s.model, "^%s*(.-)%s*$", "%1")
	local agent = string.lower(string.gsub(s.agent, "^%s*(.-)%s*$", "%1"))
	local llmProvider = string.lower(string.gsub(s.llmProvider, "^%s*(.-)%s*$", "%1"))
	if provider == "" or baseUrl == "" or model == "" then
		s.message = "Jev Provider, Base URL, and Model are required."
	elseif not string.match(baseUrl, "^https?://[^%s]+$") then
		s.message = "Base URL must start with http:// or https:// and include a host."
	elseif not AGENTS[agent] then
		s.message = "Coding Agent must be opencode, claude, or codex."
	elseif not PROVIDERS[llmProvider] then
		s.message = "LLM Provider is not supported."
	elseif s.apiKey == "" and not ((d.editor.account or {}).jev or {}).configured then
		s.message = "Jev API Key is required for the first setup."
	elseif not d.editor:connected() or not d.editor.brainSetup then
		s.message = "Connect to a compatible local agent service before saving."
	else
		local sent = d.editor:saveSetup({ coding_agent = agent, llm_provider = llmProvider,
			jev = { provider = provider, base_url = baseUrl, model = model, api_key = s.apiKey },
			keys = { llm = s.llmKey } })
		if sent then
			s.message = "Settings saved to the local agent service."
			return
		end
		s.message = "Settings were not sent. Reconnect to the local agent service and try again."
	end
end

function SetupPage.render(d: any, frame: Frame)
	if T.focused and T.focused:IsDescendantOf(frame) then
		if not d.setupWaits then
			d.setupWaits = true
			local box = T.focused :: TextBox
			box.FocusLost:Once(function()
				d.setupWaits = false
				task.defer(function()
					if d.setupOpen then SetupPage.render(d, frame) end
				end)
			end)
		end
		return
	end
	local s = d.setup
	if type(s) ~= "table" then
		SetupPage.open(d)
		s = d.setup
	end
	T.clear(frame)
	local sc = T.scroll(frame, "Scroll")
	T.list(sc, 0)
	local v = T.column(sc, MAX_WIDTH, { 20, 28, 20, 20 }, 14)
	T.label(v, "Set up local keys", "heading")
	T.label(v, "Jev and coding-agent settings are saved by the local Autopilot service.", "dim")
	local jev = T.plate(v, { gap = 10, name = "Jev" })
	T.label(jev, "Jev decision provider", "caps", { wrap = false })
	if type(((d.editor.account or {}).jev or {}).error) == "string" and ((d.editor.account or {}).jev or {}).error ~= "" then
		T.label(jev, ((d.editor.account or {}).jev or {}).error, "mono")
	end
	field(jev, "Provider", s.provider, "custom-jev", function(value) s.provider = value end)
	field(jev, "Base URL", s.baseUrl, "https://your-endpoint.example.com", function(value) s.baseUrl = value end)
	field(jev, "Model", s.model, "jev-1.13.0", function(value) s.model = value end)
	local keyLabel = if ((d.editor.account or {}).jev or {}).configured then "API Key (leave blank to keep saved key)"
		else "API Key"
	field(jev, keyLabel, s.apiKey, "Required for first setup", function(value) s.apiKey = value end)
	local llm = T.plate(v, { gap = 10, name = "CodingAgent" })
	T.label(llm, "Coding agent", "caps", { wrap = false })
	field(llm, "Coding Agent", s.agent, "opencode, claude, or codex", function(value) s.agent = value end)
	field(llm, "LLM Provider", s.llmProvider, "anthropic, openai, opencode, openrouter, deepseek, google",
		function(value) s.llmProvider = value end)
	field(llm, "LLM API Key", s.llmKey, "Optional", function(value) s.llmKey = value end)
	if s.message ~= "" then
		T.label(v, s.message, "small", { color = if string.find(s.message, "saved", 1, true) then C.success else C.red })
	end
	local row = T.row(v, 8, true)
	T.button(row, "Save settings", "primary", function() save(d); SetupPage.render(d, frame) end)
	T.button(row, "Close", "quiet", function() d:closeSetup() end, true)
end

return SetupPage

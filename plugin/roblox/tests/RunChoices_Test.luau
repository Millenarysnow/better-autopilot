-- Run-choice parsing against the account frame contract in docs/protocol.md.
local RC = require("../src/RunChoices")

local failed, passed = 0, 0
local function check(name: string, ok: boolean)
	if ok then passed += 1; print("PASS  " .. name)
	else failed += 1; print("FAIL  " .. name) end
end

local ACCOUNT = { type = "account", mode = "own_keys", run_choices = {
	agents = {
		{ id = "opencode", label = "OpenCode", models = { { id = "claude-opus-5-5", label = "Claude Opus 5.5" } } },
		{ id = "claude", label = "Claude Code", models = { { id = "claude-opus-5-5", label = "Claude Opus 5.5" } } },
	},
	chosen = { agent = "claude", model = "claude-opus-5-5" },
} }

local function pick(agent: string, model: string)
	return { agent = agent, model = model }
end

check("missing run_choices is not offered", not RC.of({ type = "account", mode = "none" }).offered)
local choices = RC.of(ACCOUNT)
check("account frame agents become labelled choices", choices.offered and #choices.items == 2
	and choices.items[1].label == "Claude Opus 5.5 · OpenCode")
check("chosen pair is retained", choices.chosen.agent == "claude" and choices.chosen.model == "claude-opus-5-5")
check("selected pair starts the run box", RC.start(choices, nil, false) == 2)
check("saved pair is matched by agent and model", RC.start(choices, pick("opencode", "claude-opus-5-5"), false) == 1)
local at, missing = RC.start(choices, pick("codex", "gpt-6.1-sol"), false)
check("unavailable saved pair falls back to chosen pair", at == 2 and missing)
local commandLine = RC.of({ run_choices = { agents = ACCOUNT.run_choices.agents,
	chosen = ACCOUNT.run_choices.chosen, command_line = true } })
at, missing = RC.start(commandLine, pick("opencode", "claude-opus-5-5"), false)
check("command-line selection takes precedence", at == 2 and not missing)
check("in-box pick takes precedence over command line", RC.start(commandLine, pick("opencode", "claude-opus-5-5"), true) == 1)

local malformed = RC.of({ run_choices = { agents = { false, { id = "", models = {} },
	{ id = "codex", label = "Codex", models = { false, { id = "", label = "bad" }, { id = "gpt-6.1-sol" } } } } } })
check("malformed agents and models are skipped", #malformed.items == 1 and malformed.items[1].label == "gpt-6.1-sol")
local many = {}
for i = 1, RC.MAX + 10 do table.insert(many, { id = "m" .. i, label = "Model " .. i }) end
local cut = RC.of({ run_choices = { agents = { { id = "claude", models = many } } } })
check("large model lists are capped", #cut.items == RC.MAX and cut.items[RC.MAX].model == "m" .. RC.MAX)

local run = { kind = "auto" }
RC.addTo(run, choices, choices.items[1])
check("start frame sends the chosen agent and model", run.agent == "opencode" and run.model == "claude-opus-5-5"
	and run.own == nil)
local kept = RC.kept({ agent = "claude", model = "x" })
check("valid saved pair is read and malformed pair is ignored", kept.agent == "claude" and RC.kept("junk") == nil
	and RC.kept({ agent = "claude" }) == nil)

local y, h = RC.listPlace(100, 128, 600, 148)
check("model list opens below when it fits", y == 130 and h == 148)
y, h = RC.listPlace(200, 228, 260, 148)
check("model list opens above when the dock is short", y == 50 and h == 148)
y, h = RC.listPlace(60, 88, 140, 148)
check("model list uses the larger side and scrolls", y == 0 and h == 58)
y, h = RC.listPlace(20, 48, 160, 148)
check("model list uses remaining room below", y == 50 and h == 110 and y + h == 160)

print(string.format("\n%d/%d checks passed", passed, passed + failed))
if failed > 0 then error("run choices: " .. failed .. " failed") end

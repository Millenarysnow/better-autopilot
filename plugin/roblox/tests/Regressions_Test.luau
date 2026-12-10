-- Load under ServerStorage.UnitTest.Cases with the plugin sources in UnitTest.Modules.
-- These cases use native Roblox values and in-memory plugin settings; no network or account access.
return function(t)
	local root = script.Parent.Parent.Modules
	local Values = require(root.Values)
	local Paths = require(root.Paths)
	local Settings = require(root.Settings)
	local Editor = require(root.Editor)
	local Host = require(root.Host)

	-- Serialized orientation survives a read/write round trip and position-only editing.
	t.test("preserves rolled CFrames", function()
		local original = CFrame.new(1, 2, 3) * CFrame.fromEulerAnglesYXZ(0.3, 0.4, 1.1)
		local encoded = Values.toJson(original)
		encoded.position = { x = 10, y = 20, z = 30 }
		local restored = Values.fromJson(encoded, original)
		t.expect.near((restored.UpVector - original.UpVector).Magnitude, 0, 0.01)
		t.expect.near((restored.LookVector - original.LookVector).Magnitude, 0, 0.01)
		t.expect.equal(restored.Position, Vector3.new(10, 20, 30))
	end)

	-- Discovered duplicate paths resolve to their own instances, never ordinal guesses.
	t.test("resolves discovered duplicate sibling paths", function()
		local folder = Instance.new("Folder")
		folder.Name = "AutopilotPathRegression"
		folder.Parent = workspace
		local ok, err = pcall(function()
			local a, b = Instance.new("Part"), Instance.new("Part")
			a.Name, b.Name = "Coin", "Coin"
			a.Parent, b.Parent = folder, folder
			local pa, pb = Paths.of(a), Paths.of(b)
			t.expect.truthy(pa ~= pb and string.find(pa, "Coin@") and string.find(pb, "Coin@"))
			t.expect.equal(Paths.resolve(pa), a)
			t.expect.equal(Paths.resolve(pb), b)
			a:Destroy()
			t.expect.equal(Paths.resolve(pa), nil)
			t.expect.equal(Paths.resolve(pb), b)
		end)
		folder:Destroy()
		assert(ok, err)
	end)

	-- The local protocol sends Jev and coding-agent keys to save_setup without a fixed provider.
	t.test("sends local setup using the save_setup protocol", function()
		local sent = {}
		local editor = setmetatable({ brainSetup = true, account = {},
			link = { url = "ws://127.0.0.1:8765/v1/bridge", httpUrl = "", connected = true, role = "service", transport = "test", send = function(_, f)
				table.insert(sent, f)
				return true
			end } }, Editor)
		t.expect.truthy(editor:saveSetup({ coding_agent = "opencode", llm_provider = "openrouter",
			jev = { provider = "custom", base_url = "https://jev.example.com", api_key = "", model = "jev-test" },
			keys = { llm = "llm-key" } }))
		t.expect.equal(sent[1].type, "save_setup")
		t.expect.equal(sent[1].jev.base_url, "https://jev.example.com")
		t.expect.equal(sent[1].jev.api_key, "")
		t.expect.equal(sent[1].keys.llm, "llm-key")
		local remote = setmetatable({ brainSetup = true, account = {}, lastStatus = "", status = function(self, text)
			self.lastStatus = text
		end,
			link = { url = "wss://brain.example.com/v1/bridge", httpUrl = "", connected = true, role = "service", send = function(_, f)
				table.insert(sent, f)
				return true
			end } }, Editor)
		t.expect.falsy(remote:saveSetup({ jev = { api_key = "secret" }, keys = { llm = "secret" } }))
		t.expect.equal(#sent, 1)
		t.expect.truthy(string.find(remote.lastStatus, "non-loopback", 1, true) ~= nil)
	end)

	-- Runs are available as soon as the local service connects.
	t.test("starts runs when the local service connects", function()
		local sent = {}
		local editor = setmetatable({ plugin = {}, listeners = {}, runActive = false, account = {},
			link = { connected = true, role = "service", transport = "test", send = function(_, f)
				table.insert(sent, f)
				return true
			end } }, Editor)
		t.expect.truthy(editor:startRun({ goal = "test" }))
		t.expect.equal(sent[1].type, "start")
	end)

	-- Detach releases held input state and clears queued events even when repeated.
	t.test("detach clears held inputs and events", function()
		local held = { W = true }
		local host = setmetatable({ side = "client", attached = true, events = { { kind = "log" } },
			onDetach = function() table.clear(held) end }, Host)
		host:_onFrame({ to = "client", type = "detach" })
		t.expect.equal(next(held), nil)
		t.expect.equal(#host.events, 0)
		t.expect.equal(host.attached, false)
		host:_detach()
		t.expect.equal(next(held), nil)
	end)
end

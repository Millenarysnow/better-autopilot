# Autopilot

Autopilot is a local, general-purpose game playtesting system. It explores levels, tests behavior, verifies claims, and pursues goals in Unreal Engine, Unity, Godot, and Roblox Studio. The Python agent service connects to editor plugins over a local bridge.

This fork removes Aura sign-in, billing, relaying, and run sharing. Configure the decision provider locally in `preferences.json` under `jev`. The supported fields are `provider`, `base_url`, `api_key`, `model`, `timeout`, and `headers`. The service requires a valid configuration and never silently falls back to a hosted provider. Coding-agent keys and selection remain in the local `autopilot.env` file.

## Install

Download or build the package for your engine, then follow its setup instructions.

- **Unreal Engine 5**: Copy `Autopilot/` into the project's `Plugins/` folder. Use a package built for the project's engine version. On Windows, `tools/build_unreal.ps1` can build against a locally installed engine.
- **Unity 6**: Add the provided `.tgz` package through Package Manager.
- **Godot 4.7+**: Copy `addons/autopilot/` into the project and enable the plugin.
- **Roblox Studio**: Install the agent service with the included installer, copy `Autopilot.rbxmx` to Studio's Plugins folder, and run `autopilot serve` in a terminal before using the plugin.

The installer's first run installs the local `autopilot` command. Install and update instructions are included with each release package under `packaging/standalone/README.md`.

## Configure Jev

Create the Autopilot user settings directory and add `preferences.json` with a version 1 local configuration. For example:

```json
{
  "version": 1,
  "onboarded": true,
  "jev": {
    "provider": "My provider",
    "base_url": "https://jev.example.com/v1",
    "api_key": "your-key",
    "model": "your-model",
    "timeout": 1.5,
    "headers": {}
  }
}
```

The settings directory is `%LOCALAPPDATA%\Autopilot` on Windows, `~/Library/Application Support/Autopilot` on macOS, and `$XDG_CONFIG_HOME/Autopilot` or `~/.config/Autopilot` on Linux. `autopilot serve` reads this local configuration. The setup protocol and validation details are in [docs/protocol.md](docs/protocol.md).

Set the coding agent in `autopilot.env` with `AUTOPILOT_AGENT` (`opencode`, `claude`, or `codex`), its provider via `AUTOPILOT_OPENCODE_PROVIDER` when using OpenCode, and the matching provider API key. See `.env.example` for development environment settings.

## Run

Open the Autopilot panel in the editor and submit an exploration, test, verification, or goal. The agent service starts with the editor plugin. You can also start it yourself with `autopilot serve` before opening the editor. For Claude Code or Codex, run `autopilot connect claude` or `autopilot connect codex`, then ask your coding agent to use Autopilot.

Autopilot stores memory, recordings, and run artifacts locally. Use **Settings > Uninstall** in the editor or `autopilot uninstall` to remove the service. Uninstallation keeps project memory by default, with an option to remove it.

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, tests, architecture, and engine-plugin guidance. The project uses the Apache License 2.0. Plugin fonts include their own SIL Open Font License notices.

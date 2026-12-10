# Autopilot for Godot

Autopilot connects the Godot editor to a local agent service. Use the dock to configure a decision model, choose a coding agent, run playtests, and inspect reports and model usage.

## Install

Copy `addons/autopilot` into a Godot project, then enable **Autopilot** in **Project > Project Settings > Plugins**. The plugin targets Godot 4.7 or later.

The release bundle includes an agent-service installer. In a repository checkout, install the Python package in the project environment and start the service with `python -m autopilot serve`.

## First-run setup

The setup page configures Jev, the Coding Agent, the LLM Provider, and the corresponding keys. Jev requires a provider name, an HTTP or HTTPS Base URL, a model, and an API key. A blank key keeps the saved key when one already exists. If no key exists, setup reports the missing key.

The available Coding Agents are OpenCode, Claude Code, and Codex. Claude Code uses Anthropic, Codex uses OpenAI, and OpenCode lets you choose an LLM provider. Enter the provider key used by the selected agent.

After configuration, setup starts or installs the local agent service when available. Continue once it connects. The optional first exploration runs after setup when the project has no saved memory.

## Settings and local files

The Settings page shows the local account state, Jev configuration, Coding Agent and LLM Provider, masked key values, model usage, Research agent and Bug detectors controls, project instructions, and project settings.

User-wide settings are stored under `Autopilot` in the platform's normal application-data directory.

| File | Purpose |
| --- | --- |
| `preferences.json` | Version, onboarding state, Jev configuration, and optional Research agent choice. Unknown top-level and Jev fields are preserved during writes. |
| `autopilot.env` | Coding Agent, OpenCode's LLM Provider, and LLM API keys. Existing unrelated lines are preserved. |
| `brain.json` | Address and process information announced by the local agent service. |

On Windows, the directory is `%LOCALAPPDATA%\Autopilot`. On macOS it is `~/Library/Application Support/Autopilot`. On Linux it is `$XDG_CONFIG_HOME/Autopilot`, or `~/.config/Autopilot` when `XDG_CONFIG_HOME` is unset.

Jev settings are stored in `preferences.json` under `jev`.

```json
{
  "version": 1,
  "onboarded": true,
  "jev": {
    "provider": "custom-jev",
    "base_url": "https://jev.example/v1",
    "api_key": "your-jev-key",
    "model": "jev-1"
  }
}
```

The Jev key is local configuration and is not included in the editor's `account` frame. That frame contains a masked key label, provider metadata, configured state, and the available agent/model choices. Keys shorter than eight characters have no mask.

## Dock workflow

The dock connects to the URL configured under **Advanced**. An empty URL uses `ws://127.0.0.1:8765/v1/bridge` and follows the local agent service's `brain.json` announcement. The optional access token is sent as a bearer token.

The agent service starts automatically when the editor is interactive, the configured URL is the default, and an executable is available. Use **Agent service command** under Advanced to specify a Python executable or another launcher. Installation and service logs are kept in the user settings directory.

Enter a prompt to verify a fix, explore the project, or pursue a goal. When the service supplies model choices, the run box displays them and remembers the selected choice for the current project. Runs use real-time play. Stop or steer a run from the dock, then inspect its result, activity feed, recording, findings, and policy log.

The Settings page stores token usage per project in `.godot/editor/autopilot_usage.json`. Run history is stored separately in the project editor settings directory. Removing the service can keep or remove local project memory.

## Command-line playtests

The game's Autopilot autoload accepts the following options.

| Option | Meaning |
| --- | --- |
| `--playtest=verify` | Verify a claim. |
| `--playtest=goal` | Pursue a goal. |
| `--playtest=explore` | Explore the project. |
| `--playtest-claim=TEXT` | Claim to verify. |
| `--playtest-goal=TEXT` | Goal to pursue. |
| `--playtest-minutes=N` | Exploration duration. |
| `--playtest-url=URL` | Agent-service WebSocket URL. |
| `--playtest-token=TOKEN` | Optional bearer token. `AUTOPILOT_PLAYTEST_TOKEN` is used when omitted. |
| `--playtest-report-dir=PATH` | Destination for result and report files. |
| `--playtest-research=0\|1` | Optional per-run Research agent choice. |

The corresponding `-PlaytestName=VALUE` form is accepted for automation tools. The command line does not offer a data-sharing option.

## Protocol support

The editor bridge implements the local `account`, `save_setup`, and `save_preferences` frames. Account status follows the service's `own_keys` or `none` state and includes Jev configuration metadata and locally available run choices. Setup writes merge Jev fields into `preferences.json` and Coding Agent settings into `autopilot.env`. Empty Jev and LLM keys preserve existing keys.

Jev Base URLs must use HTTP or HTTPS and include a host. Model and API key are required unless an existing API key is retained by leaving the key field blank. Invalid settings are reported in the editor.

The editor and game exchange playtest frames over the WebSocket bridge and the Godot debugger. The editor owns the connection, play-session control, editor context, and project-file access. The game's Autopilot autoload handles runtime context, input, screenshots, recordings, and session requests.

## Tests

Set `AUTOPILOT_GODOT` to a Godot 4.7+ console executable, then run the headless plugin checks.

```powershell
python plugin/godot/tests/units.py
python plugin/godot/tests/ci_test.py
```

The plugin source checks run from the repository root.

```powershell
python -m pytest -q tests/test_plugin_source.py
ruff check plugin/godot
```

The source check verifies editor/game feature declarations, including that neither Godot hello advertises the multi-player feature currently reserved for Unreal.

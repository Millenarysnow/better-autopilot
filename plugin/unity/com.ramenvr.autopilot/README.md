# Autopilot for Unity

Autopilot runs inside the Unity Editor or a Development player build. It connects to the local agent service over a WebSocket, reads the open project, plays the game, and reports what it finds.

## Requirements

- Unity 6.0 or later.
- The Autopilot agent service, started with `autopilot serve`. The package can install and start the bundled service. A repository checkout can use **Agent service command** in Unity Preferences.
- The Input System, uGUI, TextMeshPro, and UI Toolkit integrations are optional.

## Install

For a release archive, install `com.ramenvr.autopilot-<version>.tgz` through **Window > Package Manager > + > Install package from tarball**.

For a repository checkout, choose **Install package from disk** and select `plugin/unity/com.ramenvr.autopilot/package.json`, or add the package path to `Packages/manifest.json`.

Open **Window > Autopilot** to start the local setup.

## Run a playtest

Describe what to verify, achieve, or explore and press **Run**. Autopilot classifies the request, starts Play mode when needed, and displays progress on the **Live** and **Feed** tabs. **Stop** ends a run early. **Steer** sends a hint or redirects the current attempt.

The **Model** picker lists the local agent service's available choices. A selection is kept for the project in `UserSettings/AutopilotPlaytest.json`. The time limit and Design brief are stored there as well. **Run again** reuses the original request and model selection.

The **Result** tab shows findings, evidence, and any recording. Reports and recordings are kept under `Logs/Playtest`. The **History** retains the latest 50 runs in `UserSettings/AutopilotRuns`, including their Feed and result data. The **Policy log** tab displays policy steps when the service provides them and the setting is enabled.

Autopilot can read scenes, prefabs, ScriptableObjects, input actions, and UI controls. It can drive keyboard, pointer, touch, and gamepad input. Optional features include video capture, scene framing for findings, bug detectors, project instructions, and Codex export.

## Local configuration

Unity Preferences are available through **Edit > Preferences > Autopilot** on Windows and Linux, or **Unity > Settings > Autopilot** on macOS. The same page configures the agent service URL, access token, service command, default Explore minutes, Design brief, policy log, and Jev connection.

Jev settings are saved to `preferences.json` in the per-user Autopilot settings directory. The `jev` object contains `provider`, `base_url`, `model`, and `api_key`. The API key is stored locally and is not sent in the bridge hello. A blank key in the Preferences form keeps the previously saved value. The base URL must use HTTP or HTTPS, and the model and key are required.

The settings file is located under `%LOCALAPPDATA%\Autopilot` on Windows, `~/Library/Application Support/Autopilot` on macOS, or `$XDG_CONFIG_HOME/Autopilot` and otherwise `~/.config/Autopilot` on Linux. The agent service and Unity plugin use the same file. See [the account and setup protocol](../../../docs/protocol.md).

## First-run setup

The setup opens Unity Preferences to configure Jev, then guides installation or connection to the agent service. It offers an optional first Explore run when the service reports no existing project memory. Setup completion is stored as `onboarded` in `preferences.json`.

If a custom agent service URL is configured, Unity waits for that service instead of installing a local one. **Rerun setup** is available from the Settings page and the window menu.

## Connecting

After setup, the Editor connects automatically and starts the local service when needed. The connection card shows its status, URL, and any installation or connection error. Use **Reconnect** after disconnecting manually. Command-line and batch-mode launches follow their supplied connection options.

Another Editor extension can carry the connection through `Autopilot.Playtest.Editor.HostLink`. The host provides frames to the plugin, and the plugin continues to expose the normal Unity playtest window.

## Settings and removal

The Settings page includes local Jev and service status, project usage by model, the Research agent option, Bug detectors, Design brief, project instructions, Policy log, Claude Code and Codex setup commands, and **Uninstall Autopilot**.

Uninstall removes the agent service and local configuration from this computer. Project memory can be retained or deleted. Run reports and recordings in a project remain under that project's `Logs/Playtest` directory. Remove the package from each project through Package Manager to finish.

## Player builds and CI

Development player builds can connect to a service using the `Playtest` command-line option and can export reports to a configured directory. Batch-mode Editor runs are supported for CI. See `Editor/Headless.cs` and `Tests~/smoke.py` for the test-game workflows.

## Source and tests

Runtime code lives in `Runtime/`. Editor windows and service management live in `Editor/`. Unity EditMode tests are in `Tests/Editor/`. `Tests~/account_standin.py` starts a local stand-in to verify Jev account frames, and `Tests~/smoke.py` exercises the playtest protocol against a headless test game.

From the repository root, run:

```powershell
F:\Others\better-autopilot\.venv\Scripts\ruff.exe check plugin/unity
F:\Others\better-autopilot\.venv\Scripts\python.exe -m pytest -q tests/test_plugin_source.py
```

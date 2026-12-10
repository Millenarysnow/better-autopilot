# Autopilot: AI playtesting for Unreal Engine

Autopilot is an Unreal Engine 5 plugin that lets an AI agent play your game to test it. A prompt is one of four types:

- **Exploration**, e.g. "Explore the crafting system in Lvl_Main.": the agent explores the game for a set number of
  minutes and reports likely bugs: engine errors, Blueprint runtime errors, things falling out of the world,
  teleports, values over their maximum, on-screen counts above their limit, and more.
- **Testing**, e.g. "Go through the currently open level and tell me everything that looks wrong.": an exploration
  asked for in your own words, with a report of the problems found.
- **Verification**, e.g. "Verify that the tree shakes when you hit it with an axe.": the agent plays the game to
  check it and answers **CONFIRMED**, **DENIED** or **INCONCLUSIVE**, with evidence.
- **Goal**, e.g. "Kill the boss while keeping your health above 20% of its maximum value.": something to get done in
  play, achieved or not.

For every prompt, Autopilot starts Play In Editor by itself, reads your project's code, tries things in the game and
plays according to your prompt; when it is done, the play session ends by itself and the report opens.

The plugin is only the game-side half. The decisions are made by the **agent service**, a separate program
from this repository that runs the language models. In the editor, the plugin installs it once (from the installer
it carries in a release download) and starts it itself, hidden, whenever it connects and none is running; it ends
with the editor (see [The agent service](#the-agent-service)). You can also run it yourself with `autopilot serve`
(`python -m autopilot serve` from the repository). The plugin connects out to it over a WebSocket (by default
`ws://127.0.0.1:8765/v1/bridge`, or wherever it says it listens), and the service then reads the game and presses
its controls through the plugin, in JSON messages (a versioned protocol, `protocol: 1`).

In the code, the plugin's modules are still called `AutopilotPlaytest`, `AutopilotPlaytestEditor` and `AutopilotCodex`;
the plugin itself (`Autopilot.uplugin`) and its editor tab are called Autopilot.

## Requirements

- Unreal Engine 5.4-5.8, on Windows or macOS (the releases build Win64 and Mac for each).
- The Enhanced Input plugin (enabled automatically).
- The agent service: the release download's plugin carries its installer (`AgentService/`), which the first-run
  setup runs. From a repository checkout, set **Agent service command** (see [Settings](#settings)) or run
  `python -m autopilot serve` yourself; see [Running from a clone](../../../CONTRIBUTING.md#running-from-a-clone).

## Install

1. Copy this folder into your project as `<YourProject>/Plugins/Autopilot/`.
2. Build it:
   - **C++ project**: regenerate project files and build your editor target, or just open the project and
     let the editor build the plugin.
   - **Blueprint-only project**: the editor can't compile C++ for you, so build the plugin once with
     `RunUAT BuildPlugin` (see [Building](#building)) and copy the packaged output, which includes
     `Binaries/Win64`, into `Plugins/Autopilot/` instead.
3. Open the project. Click the orange **Autopilot** icon on the level editor toolbar (or **Window > Tools >
   Autopilot**) to open Autopilot.

To update, put the new download's `Autopilot` folder in `Plugins/` (in place of the old one, or copied over it) and
open the project: there is no need to delete `Binaries` or `Intermediate` (yours or the plugin's). The first time it
connects, the plugin runs the agent service it carries: it installs it over an older one and replaces an older
one still running (see [The agent service](#the-agent-service)).

## First-run setup

The first time you open the **Autopilot** tab, setup asks for a local Jev provider configuration, an optional Coding Agent and LLM provider configuration, and whether to start the agent service. A first Explore run is offered when the service reports that it has no memory for the game.

### Local Jev configuration

The setup form stores Jev settings in `preferences.json`, in the same user settings folder as `autopilot.env`. The values are under the `jev` object:

```json
{
  "jev": {
    "provider": "my-provider",
    "base_url": "https://api.example.com/v1",
    "model": "decision-model",
    "api_key": "your-provider-key"
  }
}
```

`provider` is an optional display/provider identifier. `base_url`, `model` and `api_key` are required to configure Jev. The setup validates the URL, model and key before saving. When replacing an existing key, leaving the key field empty keeps the saved value. The key stays in the local user settings file and is not written to the project.

Coding Agent and LLM provider choices are saved in `autopilot.env` beside `preferences.json`. The agent can be Claude Code, Codex or OpenCode. Claude Code uses Anthropic, Codex uses OpenAI, and OpenCode lets you select its supported LLM provider. LLM keys are saved using the environment variable for the selected provider. Empty key fields preserve any existing key.

### Finish setup

After configuration, the setup can install and start the agent service. If it is already running, Autopilot connects to it. The optional first Explore step appears only when the service reports that the game's memory is empty. Use **Rerun setup** on the Settings page to edit the local configuration later. Setup choices and Jev configuration are shared by the Unreal, Unity and Godot plugins on this computer.

## The agent service

Once the first-run setup is done, the editor connects by itself (when it starts and when the tab opens; not after you
press **Disconnect**, for the rest of the editor session, until **Reconnect** on the connect card). With the Agent
With the Service URL left at its default, connecting starts the agent service when none is running:

- **Finding it**: the **Agent service command** setting if set (a full command line, e.g.
  `C:\autopilot\.venv\Scripts\python.exe -m autopilot`); it is used as it is, never updated or replaced. Else, in a
  release download (its `AgentService/` folder has the installer and `agent-service.json`), the agent service it
  carries, where its installer puts it (`%USERPROFILE%\.local\bin\autopilot.exe`, `~/.local/bin/autopilot`): when the
  one there was installed from another download (the `agent-service.json` the installer copies next to
  `autopilot.env` names another wheel), or it isn't there but an `autopilot` is on `PATH`, the plugin installs its own
  first, then starts it (once per editor session; if updating fails, the one installed starts). An `autopilot`
  elsewhere on `PATH` is never used. Nothing installed at all: the tab offers **Install** (the first-run setup's step
  2). Without the installer (a repository checkout): `autopilot` on `PATH`, else the installer's place; none: the tab
  says how to set it up.
- **Starting it**: one already running (it says where it listens in `Autopilot/brain.json`) is used: a second one is
  never started. In a release download, only if it was built from the same commit as the one the plugin carries
  (`brain.json` and `agent-service.json` both name it), unless **Agent service command** is set: an older one is
  stopped (only if its program is `autopilot` or a Python and its process is the one that wrote `brain.json`: created
  before the `started` time it wrote there, so a process id reused since by another program is never stopped; anything
  else, or a `brain.json` that doesn't say when it started, is left running and used), its `brain.json`
  removed, and the plugin's own installed if needed and started. The log says so (`[Autopilot] An older agent service
  was running (pid N): replacing it with this plugin's`). This happens once per editor session (one that comes back is
  used), never to the one the plugin is connected to. So installing a new download is only: unzip it into `Plugins/`
  and open the project. Else the plugin runs `autopilot serve --port 0 --exit-with <the editor's process id>`, hidden, with its
  output in `Autopilot/logs/agent-service-<date-time>.log` (the 5 newest are kept), waits up to 30 s for it to say
  where it listens, and connects. If it stops before that, the tab says **The agent service stopped** with **View
  logs**. It ends with the editor that started it; other editors on the computer use the same one, and once it has
  ended the next connect starts a new one. One that ends within a minute of starting isn't started again until you
  press **Try again**.
- **Installing it**: a release download carries the installer in `Plugins/Autopilot/AgentService/` (a `autopilot-*.whl`,
  `install.ps1`, `install.sh`). **Install** runs `powershell -NoProfile -ExecutionPolicy Bypass -File install.ps1`
  (`sh install.sh` elsewhere), hidden, with its output in `Autopilot/logs/install-<date-time>.log`. It is needed once
  per computer.

The processes are watched on threads of their own: nothing waits on the editor's game thread.

## Quick start (editor)

1. In the editor, open the **Autopilot** tab: the orange **Autopilot** icon on the toolbar, or **Window > Tools > Autopilot**,
   and finish the [first-run setup](#first-run-setup) the first time.
2. The tab connects by itself, and the plugin starts the agent service if none is running (see
   [The agent service](#the-agent-service)); **New run** then says **● CONNECTED** and the address at its foot, with
   **Disconnect**. Until then the connect card says what is happening (**Agent service**, **Not connected**:
   connecting, installing, starting, or why it can't, with what to do: **Install**, **Try again**, **Try now**,
   **View logs**, **Stop**; disconnected after a run was shown: **Back to the last
   run**), and **Advanced** unfolds the **Agent service URL**, the **Access token** and the **Agent service command**
   (kept when you press Enter or leave the field; the same settings as in Editor Preferences). A run shown while
   there is no connection says so in a bar over it (**Reconnecting to the agent service…** with **Details**, or **Not
   connected to the agent service** with **Reconnect**). To run it yourself instead (e.g. from the repository:
   `python -m autopilot serve`), start it first: the plugin uses one already running.
3. Type what to do in the box, in your own words, and press **Run** (in the box, at its right). The **Time limit**
   beside it (minutes; it starts at the one you last set, 30 the first time, kept per project) bounds every kind of run. As the run starts,
   the decision model reads which of the four types the words ask for, and the run shows that type from then on:
   - **Exploration**: explore the game or a part of it for bugs, e.g. "Explore the crafting system in Lvl_Main.",
     "Find bugs in the shop". The agent plays for the Time limit's minutes, with the **Design Brief** setting as what
     the game should do. Its report's status is **EXPLORED**.
   - **Testing**: a test in your own words, asking for the problems to be reported, e.g. "Go through the currently
     open level and tell me everything that looks wrong.". It plays as an exploration; its report's status is
     **GAME TESTED**.
   - **Verification**: a claim or a question about the game, e.g. "Verify that the tree shakes when you hit it with an
     axe.", "Can the player swim?". The Time limit is the whole run's.
   - **Goal**: something to get done, e.g. "Kill the boss while keeping your health above 20% of its maximum
     value.". The Time limit is the whole run's.

   The **Model** dropdown left of the Time limit (shown when the agent service offers a choice) selects the model for
   the run. It lists models available to the selected Coding Agent, with a reason beside any unavailable choice. Your
   pick is kept for this project only. Other projects and runs from other editors are not changed by it. A project
   without a saved pick starts with the agent service's chosen model. A model this project kept that is no longer
   offered leaves the box on the agent service's choice, and **Run** explains the change on the status line. **Run again**
   plays the run's own model.

   The agent service reads the command line's prompts the same way. Runs are real time: the game runs on while the
   agent decides. The agent starts Play In Editor by itself when it needs the game running, and ends it when the run
   is done.

   Play In Editor plays the level open in the editor, unless the prompt means another ("In Lvl_Arena, verify that
   ...", "Explore the Harbor level", "in the desert one", `/Game/Maps/Harbor`): the agent picks it from the project's
   levels before it starts playing. That level plays without being opened in the editor (the play session's map
   override): the open level and its unsaved changes stay as they are.

   Before it starts Play In Editor, the plugin compiles the blueprints that changed since they last compiled, as
   Play does (when the Play settings' Auto Recompile Blueprints is on). If any blueprint has compile errors, the game
   isn't started and the run ends at once: its result names each broken blueprint with the compiler's errors, so you
   can fix them and run again. A game with broken blueprints would play something else than they say, and the
   engine's dialog asking whether to play anyway would hold the run. To play with them all the same, press Play once
   and choose to play anyway: runs then play with them too, until they compile again.

While a run is going, the tab shows:

- **Live**: the stages of the run (Launch, Analyze, Probe env, Build harness, Rollout · H*n*, Process result, Report;
  each name always whole: the row wraps onto a second line when the tab is narrow; under each, how long it took, m:ss,
  the current one's so far in the accent; the stage follows the agent service's activity frames, or its status lines
  for an older one), the feed's last 10 lines (one line each, no folds; the Feed tab has them all), what the agent is doing now, its
  **Harness attempts** so far (a square each, in one row that never wraps: the newest that fit, at most 24, so the current one, outlined, is always last; the others filled; then the count of them all), and **Stop** to finish
  early (it says **Stopping…** until the result; the agent still writes its report). "Saving what it learned to
  memory", at the end, is part of the report. If the agent service supports it, a box at the foot ("Add a hint;
  Autopilot keeps playing") is where you write to the agent mid-run, e.g. when it isn't figuring something out on its
  own: "the ramp is behind the shed". **Send** (or Enter) sends it as a hint: the attempt playing now goes on, and the
  agent reads your words as soon as it next acts (at the latest when that attempt ends) and plays on from where the
  game is. **Redirect** ends the current attempt now and takes your words as the new direction ("forget the gate,
  climb the tower"). Either way the agent goes on from where the game is unless your words ask for a restart. You can
  type at any stage; both send only while the game is playing (the Rollout stage; before that their tooltips say "You
  can steer once the game is playing"). While it stops, both are locked. The Feed tab has the same box, with the same
  words. (An older agent service without hints shows one **Steer** button and "Send a steering prompt to Autopilot";
  what it sends ends the current attempt.)
- **Feed**: the run as a transcript, grouped by stage ("Nothing yet." before the first line): a heading per stage
  (Launch, Analyze, Probe, Build harness, Play, Results, Report) with its count of lines, and under it what the agent did
  and said, one line per event of the agent service's activity feed (its `activity` frames): its time (m:ss), a
  small mark for its kind (? the agent's words, R read, S searched, W wrote, P tried in the game, E episode, L looked, !
  report or alert, > what you steered, * restart, M the game's memory refined), its words and, for a call that came back
  (a probe, an episode, a look), the result's words on the same line, quieter. Under a line, a fold for each detail ("+
  the code", "the output", "what was written", "the summary", "the edit and its evidence", "the whole message"…) opens a
  mono block with it, at most 320 px tall,
  scrollable and selectable. The status lines, engine findings, what you steered ("You: …") and the result ("Result:
  Goal hit") are among them, each under its stage; the agent's findings are tagged red, the engine's by severity. An
  agent service too old to send activity frames gives the status lines alone, as before. When a run changed what the
  agent remembers about the game, its last line says so (**Memory updated**). A run's feed is saved with it, so a
  run reopened from the History shows it whole. A tab that connects again while a run goes asks the agent service for
  the events it missed (`activity_since`); an event sent twice is shown once. While the run goes and the agent service is on this computer, the tab bar says
  **● LOCAL AGENT**. The prompt box stays editable during a run.
- **Result** once it ends: the verdict above its reason, the run's recording when it has one, the evidence and the
  findings (no findings section when there are none). A run without a recording says why in one muted line where the
  player would be, **No recording:** followed by the agent service's reason (for example "the game can't be recorded
  here: it runs without rendering"; nothing when it gave none). The line is saved with the run, so the history shows it
  too. A run whose recording file is gone keeps the player, dimmed, with nothing to press, and says **The recording
  isn’t there any more.** A stopped run's reason is "Stopped before a result."; one whose connection closed first says
  **NO RESULT**. Evidence lines that start with their harness and time ("H1 12.4 s") show those in the accent. The
  recording plays in a screen under the verdict (230 px high, 200 in a narrow tab; a play/pause button, a time bar to
  scrub, the time and the length, and a button (a folder) that shows the file in File Explorer, Finder or your file
  manager); nothing plays until you press play. The
  agent service records every run it can (a game that renders: not `-nullrhi`); the plugin copies the recording into
  the run's report folder as `recording.mp4`, off the editor's game thread, so it stays with the run (a Reset memory
  doesn't take it, and runs opened from the history show it). It is played with the engine's Media Framework (Windows
  Media Foundation or Electra, both on by default); if it can't be played there, that button still shows you the file to open in another player. Each finding's severity tag says **ERROR**, **WARNING** or **INFO**. For each finding, **Show in level**
  moves the level viewport camera to where it happened (**Showing *actor***, **Showing the place in the open level**,
  or **Open the level to show this finding in it**), **Not a bug** tells the agent not to report it
  again in this project (then it says **Marked not a bug**), and **Verify a fix** fills in a new Verify run that checks
  the bug is gone ("Verify that this is fixed: …"). **Run again** (a circular arrow, filled), **Copy report** (a
  clipboard) and **Run folder** (a folder) are icons at the right of the run's id line, above its prompt; their names
  are their tooltips; **Run folder** is disabled when the folder is gone. **Copy report** copies Markdown: the prompt,
  the verdict, **Duration:** · **Harnesses:** · **Policy steps:** · **Alerts:**, the alerts as quotes, **## Reason**,
  the evidence and the findings. The direct changes' heading is **Changed directly · not through play · n** (**Changed
  directly · n** when narrow). The tab bar says the run's id, kind, **DURATION** and attempts when the tab is wide.
- **Policy log**: every step the agent's policy took, with the observation it was sent, the action
  probabilities it returned, the action it chose and how long the step took. Filter by harness and by what the step
  did, or find an action (**Find an action…**: the chosen or the current action). Picking any step, the newest too,
  pauses on it (**PAUSED ON H*n* #*step***); step with the ◀ ▶ buttons (disabled at the ends), or press **Follow
  live** to follow new steps again (**● FOLLOWING**). The legend lists the actions that ran in the harness shown (at most
  8); the footer counts every step of that harness (or of all), whatever the filters keep. **Copy step JSON** copies
  the frame as the agent service sent it (its questions' instructions left out), and **Raw JSON** shows it. The agent service only sends these to an editor on the same machine (unless it is started
  with `AUTOPILOT_INSPECT=1`), and you can turn the log off with the **Show Policy Log** setting.

Each run in the history says when it started, how long it took and its harness attempts (e.g. **Oct 19 13:25 · 03:26
· 2 attempts**). The run history (the last 50 runs) is kept in `Saved/Autopilot/Runs/`, so closing the tab or the editor loses
nothing. Older runs leave the history but keep their model usage for the Settings page (up to 1000 runs, in
`Saved/Autopilot/Runs/.usage/ledger.json`), as Unity's and Godot's do. Each run's report files are written to `Saved/Playtest/<date-time>/`.

**Settings** (the gear beside **New run**; **Back to runs** closes it) lists **This project**'s model usage (**Time**,
**Prompt**, and token counts; **No usage yet.** when there are none; plain rows, nothing to pick). The tokens the models
used are counted and saved with each run for the agent service's reports. Settings also contains the **Research agent**,
**Bug detectors** (see [Turning the detectors off](#turning-the-detectors-off)), the **Autopilot in Claude Code & Codex**
card (see [Runs from Claude Code or Codex](#runs-from-claude-code-or-codex)) and **Uninstall Autopilot**. A run's time
limit is the prompt box's own (**Time limit**, beside **Run**).

### Runs from Claude Code or Codex

You can also run Autopilot from your own Claude Code or Codex, on your Claude or ChatGPT plan: the Settings page's card
**Autopilot in Claude Code & Codex** says how ("One-time CLI setup to run Autopilot through Claude Code or Codex using
your Claude or ChatGPT subscriptions, respectively."), with `autopilot connect claude` and `autopilot connect codex`,
each with **Copy**. Then ask
it, for example, "Use Autopilot to verify that the door opens with the red key." Runs still use your decision
provider API key. Keep this project open in the editor with the tab connected: such a run shows in the tab as
one started from the prompt box would (from the Settings page too; the first-run setup, when open, stays until you
finish it), with **Started from Claude Code** (or **Started from Codex**, **Started from your coding agent**) under
its words, live and in its result, and in the history like any run. **Stop** and steering work on it as on any run.
The agent service runs one run at a time: while one goes, another can't start.

**Memory** at the bottom of the history shows how many earlier runs the agent remembers about this game (e.g. **· 12
runs**, or **· empty**). **Reset memory…** asks first, in place ("Reset memory?" / "The agent forgets what it has learned
about this game.", **Reset memory** or **Cancel**), then makes it forget, so the next run starts fresh; under the row
it says **Resetting memory…** (the button disabled), then for 8 seconds **Memory reset successful** or **Memory not reset:** and why. A
reset also takes the runs before it off the history: their files move to `Saved/Autopilot/Runs/.reset-backup/<time>/`
(kept, never listed again; the Settings page still counts their usage). Not
while a run goes (its tooltip: "A run is going: reset memory once it is done").

## Settings

Project-specific editor preferences are saved in `Saved/Config/.../EditorPerProjectUserSettings.ini` and are not committed with the project. They include the Agent Service URL, optional access token, agent service command, default Explore minutes, Design Brief and Policy Log preference.

Machine-wide setup values are saved in `Autopilot/preferences.json` in the user settings folder. The `jev` object contains `provider` (optional), `base_url`, `model` and `api_key`. The setup requires a valid base URL, model and API key. Leaving the API key field empty while editing a configured Jev entry keeps the saved key. Jev values are local to this computer and are not written into the Unreal project.

Coding Agent and LLM provider choices and keys are kept separately in `Autopilot/autopilot.env`. Claude Code uses Anthropic, Codex uses OpenAI, and OpenCode supports a selectable provider. Keys are stored under their provider's environment variable name. Empty key fields retain existing values.

The `research_agent` preference is optional. Until set, the agent service chooses whether to use its research agent. The Settings page lets you choose the preference. `-PlaytestResearch=0` or `1` overrides it for a command-line run.

## Recording and screenshots

While a run plays, the agent service can ask the plugin for a recording of the game (a few JPEG frames a second) and for stills at moments that matter. The picture is what the player sees: the game viewport with its HUD and UMG widgets, in Play In Editor only the PIE viewport (never the rest of the editor), in a game its window. The plugin never lets this slow the game: the picture is read back from the GPU without waiting for it, and scaled and encoded on worker threads; a frame whose turn comes while the one before is still being encoded is skipped. Frames are only sent while the game runs and isn't paused.

It needs a game that renders, in a window that is drawn:

- A run with `-nullrhi` (or with no game running) has no picture: the plugin says so and the run goes on without recording.
- While a run plays, the editor keeps its pace in the background and when minimized (the plugin turns the editor's slowdown off for the run, never changing Editor Preferences): Play In Editor goes on playing and recording. A standalone game's own window must stay shown: a minimized or hidden one isn't drawn, so it has no picture.
- The back buffer formats read are 8-bit RGBA/BGRA, 10-bit (HDR output) and 16-bit float.

## What the agent can do in your game

The agent uses the game's own controls, whichever input system the game uses (Enhanced Input actions, or
the legacy action and axis mappings in Project Settings > Input). It also uses the game's UI: buttons, tabs,
item slots, list entries, check boxes and combo boxes can be clicked, right-clicked and dragged, even when
the game runs headless. It can point the mouse at a place on the game's view (a spot on screen, a point in the
world or an object) and click or drag there: the game's own mouse reads (`GetMousePosition`,
`GetHitResultUnderCursor`, click events) see that place, and a click over the game's UI goes to that UI as the
mouse's would. Your computer's own cursor doesn't move.

**Multiplayer games: every player of Play In Editor.** When the editor plays several players in one process (Play
settings: Number of Players above 1, Run Under One Process on; a listen server or clients of a dedicated server), the
agent plays player 1 (the listen server's host, or the first client) and can drive the others too: each player's keys,
movement, view, on-screen texts and UI are its own. A player the agent doesn't drive stands idle where it is; the agent
drives the others when the prompt is about players together (co-op, handing things over, one player seeing another) or
when the game needs every player to go on. Play In Editor plays as you set it up: the agent never changes the number of
players or the net mode. Pointing the mouse at a place is player 1's only for now (another player's UI is clicked
through its widgets directly), and the bug detectors follow player 1's world; each player is recorded apart.

**Comparing host and client.** Each Play In Editor world (the server's, each client's) has its own copy of a replicated
actor. The agent can find an actor's copy in another world (`counterpart`: matched by the player it belongs to, its
network GUID, or its name for an actor loaded with the map; none when that world has no copy) and read the same
fields of every copy in one call, all from the same engine frame (`read_worlds`, with the frame number and each
world's net mode and game time). So a gap between the host's value and a client's is the game's own, not two reads a
frame apart: a gap that closes again is replication lag, one that stays is a desync. The plugin's `hello` lists
`"worlds"` in its `features` when it has both. A world with no copy (a client the actor isn't replicated to, a
player's controller on another player's client) answers why, and the other worlds are read as usual.

**Several runs at once: games side by side.** Your own Claude Code or Codex (through `autopilot mcp`) can keep up to
three runs going at once when it works through several requests (a list or a spreadsheet of prompts): its first run
asks for that many, and the editor then plays that many games side by side, each in a window of its own, one run in
each. They are Play In Editor started as standalone games run under one process, with a copy of your Play settings
(yours stay as they are), so each game is a game of its own: each run restarts, pauses and records only its own, and
its game looks to it like a game of one player. The Autopilot tab shows the first game's run; the other runs' results
go back to the agent that started them. Every game renders, so the editor works harder: three at once suits a strong
graphics card. `AUTOPILOT_MAX_PARALLEL` (in autopilot.env) lowers or raises the most at once.

**While a run plays, the game gets the agent's input alone.** Your own keyboard, mouse and gamepads don't reach the
game: a key or stick while the game has focus, or the mouse over the game's view, is held off before anything else in
the engine sees it, so nothing you press (or a controller in your hands) mixes with the agent's input. The rest of the
editor still answers you as usual, and its Stop shortcut (Escape by default) still stops play. The game's view doesn't
take your mouse during a run either: a game that captures and hides the mouse (an input mode of Game Only, say) would
otherwise lock your cursor inside the editor the moment it came to the front, wherever you were working. The game still
turns with the agent's mouse movement, and gets its own mouse settings back when the run ends (the next click in its
view takes the mouse, as it would). You can leave the editor or click elsewhere in it during a run: the engine lets go
of every key when the game's view loses the focus, and the keys the agent holds go down again. Between runs your input
reaches the game as usual.

While Autopilot plays in the editor, Blueprint Break on Exceptions (Editor Preferences > Experimental) is held off so
an "Accessed None" doesn't stop the game mid-run (the run reports it: `log_error`); your setting is back when the
play session ends.

Besides that, while a run plays, the plugin runs bug detectors inside the engine every frame, so short glitches
between the agent's steps are caught too. They are off in your own Play sessions, with no run going, so your game
plays at its normal speed:

| detector | fires when |
|---|---|
| `log_error` / `ensure` | an Error-level log line, an `ensure` failure, or a Blueprint runtime error such as "Accessed None" |
| `nan` | an actor's transform is NaN or infinite |
| `out_of_world` | a movable actor is below KillZ, or beyond the world bounds: past the level's own extent (what its static and stationary actors' colliding parts span, and in the editor a World Partition's bounds) by half its size (at least 2^19 units), and never within 2^20 units (UE4's world size) of the origin; `max_distance` sets a fixed distance from the origin instead |
| `teleport` | a pawn moves farther in one frame than its speed allows (not what the agent itself moved: a property it wrote, a function it called; within `teleport_after_input_seconds` (1 s) of a key, action or UI element the agent pressed it is told as `info`, "right after the agent pressed R", with `details.after_input` `{key, seconds}`: a reset key may move the player on purpose) |
| `long_fall` | a character keeps falling for 8 s |
| `hitch` | a frame takes longer than 0.75 s |
| `actor_growth` | the number of actors of one class spawned while playing keeps growing for 2 minutes (actors placed in a level, a streamed sublevel or a World Partition cell aren't counted: level streaming isn't a leak) |
| `clamp` | a project property (declared in the project's C++, Blueprints or AngelScript) is outside its `ClampMin`/`ClampMax` |
| `over_max` | a project number `X` is above its sibling `MaxX` |
| `hud_fraction` | on-screen text shows `a/b` with `a > b` (e.g. a bag showing `6/5`) |

A detector that finds more than three kinds of the same problem in a run (one `out_of_world` per class of actor) is
told once: one line in the copied report and one card naming every kind with its count (Show each opens its own
cards), and a few lines in the feed.

The agent service adds its own checks on top, confirms findings by replaying them, and can turn them into
claims to verify.

### Muting a finding

A finding your game is meant to have (a big world's far-off actors, a hitch you know of) can be
muted for the project: press **Not a bug** on it in the run's report, and it isn't reported again, in this run or the
next ones. The agent service keeps the list in `detectors.json` in the project's memory folder
(`Autopilot/memory/<project>/` in your user settings folder, or under `AUTOPILOT_MEMORY`; `memory/<project>/` when
Autopilot runs from a checkout of its repository), where you can edit it by hand:

```json
{"mute": ["out_of_world:BP_Tree", "hitch"], "max_distance": 5000000}
```

`mute` takes a finding's signature (`out_of_world:BP_Tree`: that class's) or a detector's name (`out_of_world`: all of
its findings); a muted `teleport:<kind>` mutes that kind's teleports right after the agent's key
(`teleport:<kind> after <key>`) too. The other keys are the detectors' settings (`max_distance`, `teleport_min`,
`teleport_after_input_seconds`, `hitch_seconds`, `long_fall_seconds`...). Each run sends the file to the game as it starts. Reset memory keeps it: it is your setting,
not something runs learned.

### Turning the detectors off

The Settings page's **Bug detectors** ("During gameplay, Autopilot watches for potential bugs and reports them. You can enable/disable this per-project.") turns them all off
for the project, or on again: the agent service keeps it as `"enabled": false` in the same `detectors.json`, and tells
the game at once, a run going on included. The switch shows what the agent service says (on when it doesn't say); it
can't be changed while the tab isn't connected (greyed, showing what it last knew). Connected to an agent service
older than this plugin (its `welcome`'s `features` without `"detectors"`), which would ignore the switch and go on
running the game's detectors, it is greyed and on, with "The agent service in use is older than this plugin and can't
turn them off." under it.

## Headless and CI runs (command line)

Start the game (or the editor) with `-Playtest=<kind>`. The plugin connects to the agent service on its own,
asks for the run, writes the report and exits with a code your CI can check. For example, with the agent
service already running on the same machine:

```
UnrealEditor-Cmd.exe C:/Path/To/MyGame.uproject -game -nullrhi -unattended -nosplash -log ^
    -Playtest=explore -PlaytestMinutes=30 -PlaytestReportDir=C:/ci/playtest
```

`-nullrhi` runs the game without rendering or a window, which is what you want on a build machine.

| argument | meaning |
|---|---|
| `-Playtest=explore\|verify\|goal` | the kind of run (required to start a command-line run) |
| `-PlaytestClaim="Verify that ..."` | the claim, for `verify` |
| `-PlaytestGoal="..."` | the goal, for `goal` |
| `-PlaytestMinutes=N` | the time budget, for `explore` |
| `-PlaytestTimeLimit=N` | the whole run's time limit in minutes, for `verify` and `goal` (default: the agent service's, 30 minutes) |
| `-PlaytestBrief="..."` or `-PlaytestBriefFile=<path>` | the design brief (default: the **Design Brief** setting) |
| `-PlaytestUrl=<ws url>` | the agent service (default: the **Agent Service URL** setting, else `ws://127.0.0.1:8765/v1/bridge`) |
| `-PlaytestToken=<token>` | the optional access token (also read from `AUTOPILOT_PLAYTEST_TOKEN`) |
| `-PlaytestReportDir=<dir>` | where to write the report (default `Saved/Playtest/<date-time>/`) |
| `-PlaytestConnectTimeout=<seconds>` | how long to wait for the agent service to take the run (its welcome), default 120; `0` waits forever. When it passes, `result.json` gets the `error` and the game exits with 1 |
| `-PlaytestStayOpen` | don't exit when the run is over |
| `-PlaytestResearch=0\|1` | whether this run has the research agent (default: `research_agent` in `preferences.json`; not chosen: on) |
| `-PlaytestSteps=N`, `-PlaytestAttempts=N` | passed on to the agent service; the current one ignores them |

The report folder gets `result.json`: the run's result (verdict or goal, the reason, the evidence, the
findings), plus any files the agent service sends with it.

Exit codes:

| code | meaning |
|---|---|
| `0` | CONFIRMED, goal achieved, or exploration finished (findings are in `result.json`; they don't fail the run) |
| `2` | DENIED |
| `3` | INCONCLUSIVE |
| `1` | goal not achieved, or an error (for example the agent service refused the run, or didn't take it within `-PlaytestConnectTimeout`) |

The agent service sets the code in the result (`exit_code`); the plugin uses it. While it can't reach the agent
service, the plugin retries until `-PlaytestConnectTimeout` passes. Once the run has started, a dropped connection
is retried without a limit, so still give the CI step a timeout.

## Security

The agent service can call functions and set properties in the running game through this plugin, so:

- The runtime module is **never built into Shipping** builds (`TargetConfigurationDenyList: Shipping`).
- It stays **inactive** until the editor's first-run setup is done (then the editor connects by itself; not an
  unattended editor), or you pass `-Playtest` on the command line. Only the editor starts the agent service; a game never does.
- It only makes **outbound** connections, to the URL you set. It opens no port.
- Only connect it to an agent service you trust.

Everything the agent reads from the game (property values, on-screen text, log lines) is sent to the agent
service, and from there to whichever model provider it is configured to use.

## Removing Autopilot

**From this computer**: choose **Uninstall Autopilot** in Settings. The plugin stops and removes the agent service, its local user settings (including `preferences.json` and `autopilot.env`) and the installed `autopilot` command. Choose whether to delete Autopilot's local memories when asked. Uninstall does not delete files already sent to external services by your configured agent or model provider.

The tab shows uninstall progress and offers **Set up again** after it completes. From a terminal, run `autopilot uninstall`, or `python -m autopilot uninstall` from a repository checkout. `--keep-memory` retains local memories.

**From a project**: close the editor, then delete `Plugins/Autopilot/`. The plugin does not add itself to the `.uproject` or write in `Config/`. Project-local files under `Saved/` can be removed separately, including `Saved/Autopilot/Runs/`, `Saved/Playtest/` and the optional Codex export.

## Troubleshooting

- **"Can’t reach the agent service, retrying"** The service isn't running, or is on another port or
  address. When the editor starts it with the Agent Service URL at its default, the tab says why it
  couldn't (not installed; **The agent service stopped**, where **View logs** shows its output). Otherwise check that
  `autopilot serve` is running and that **Agent Service URL** (under **Advanced**) matches its port. A firewall can also block `localhost` connections in
  rare setups.
- **"No agent service found."** The plugin has no installer (a repository checkout) and found no `autopilot`. Set
  **Agent service command** (under **Advanced**, or in the setup's step 2; e.g. the repository's
  `.venv\Scripts\python.exe -m autopilot`), or start it yourself with `autopilot serve`.
- **"Couldn't install the agent service."** **View logs** shows the installer's output
  (`Autopilot/logs/install-*.log`); it needs the internet the first time (it fetches uv and Python).
- **A refusal message, shown in red.** The agent service answered with an error, e.g. a bad or missing
  access token (check **Access Token** or `AUTOPILOT_PLAYTEST_TOKEN`), or a protocol version mismatch (update the
  plugin and the service together). Press **Try again** after fixing it.
- **The policy log stays empty.** It is only sent to an editor on the same machine as the agent service,
  unless the service runs with `AUTOPILOT_INSPECT=1`. Also check **Show Policy Log**, then reconnect.
- **Reset memory… is refused.** It only works between runs: wait for the run to finish (or press **Stop**),
  then try again.
- **The plugin doesn't load in a Blueprint-only project.** Use the packaged build from `RunUAT BuildPlugin`
  (it includes `Binaries/Win64`), not the bare source.
- **Building from the editor fails while the editor is open.** Live Coding blocks normal builds of an open
  editor. Close the editor, or use `RunUAT BuildPlugin`, which builds into a separate folder.
- **Logs.** Everything the plugin does is logged under the `LogPlaytest` category, with lines prefixed
  `[Autopilot]`.

## Building

To build the plugin on its own (for example to check a change, or to ship prebuilt binaries):

```
"C:\Program Files\Epic Games\UE_5.8\Engine\Build\BatchFiles\RunUAT.bat" BuildPlugin ^
    -Plugin=C:\path\to\repo\plugin\unreal\Autopilot\Autopilot.uplugin -Package=C:\Temp\AutopilotBuild ^
    -TargetPlatforms=Win64 -Rocket
```

Use a short `-Package` path: deep paths can go over Windows' path length limit.

**An engine built from source.** Use that engine's `RunUAT.bat` and replace `-TargetPlatforms=Win64 -Rocket` with
`-NoTargetPlatforms`: that builds the editor's binaries only, since your game builds compile the plugin's `Source/`
themselves (otherwise BuildPlugin compiles the whole engine for the game, twice). The binaries load only in the engine
that built them. In a C++ project you can skip this: put the plugin in `Plugins/Autopilot/` and build your editor
target. To make a whole download (plugin and agent service) for such an engine, run
`tools\build_unreal.ps1 -EngineDir <its folder>` from the repository (it uses `tools/package_release.py`'s
`--engine-dir`).

## Source map (for contributors)

The plugin has three modules:

**`Source/AutopilotPlaytest`** (runtime, never in Shipping): the bridge itself.

| file | what it holds |
|---|---|
| `Public/PlaytestSubsystem.h`, `Private/PlaytestSubsystem.cpp` | `UPlaytestSubsystem`: the WebSocket connection, the `hello` handshake, reconnects, the command-line run and exit codes, run reports, the event queue and heartbeats, and the policy log messages |
| `Public/PlaytestSettings.h` | `UPlaytestSettings`: the per-user settings listed above |
| `Private/PlaytestOps.h` | declarations shared by the request handlers below: every `op` the agent service sends, one file per family |
| `Private/PlaytestOps.cpp` | `Handle`, which routes each request to its op's handler, and small helpers the handlers share |
| `Private/PlaytestOpsRc.cpp` | `rc`: Remote Control compatible calls, property reads and writes, descriptions |
| `Private/PlaytestOpsSession.cpp` | `context`, `session` (start, stop, restart; in the `map` asked for; 412 with the editor's `StartProblem`, blueprints with compile errors, before anything changes), `levels`, `pause`, `timestep`, `ping` |
| `Public/PlaytestLevels.h`, `Private/PlaytestLevels.cpp` | the project's levels, and the one a run asks for by path or name (Play In Editor's map override) |
| `Private/PlaytestOpsInput.cpp` | `input`, `move`, `key`: input actions, movement, and keys held between frames |
| `Private/PlaytestRunInput.cpp` | while a run plays: your own keyboard, mouse and gamepads held off the game, and the mouse not taken by its view |
| `Private/PlaytestOpsUI.cpp` | `screen`, `ui`, `ui_act` |
| `Private/PlaytestOpsView.cpp` | `view`: what the player sees and what its body feels |
| `Private/PlaytestOpsOpenings.cpp`, `Private/PlaytestOpsSonar.cpp` | view's `openings` and `ways_up`, and its `sonar` |
| `Private/PlaytestOpsTrace.cpp` | `trace`: a line trace or sphere sweep through the played world, on the pawn's own collision channel and responses (`sight`: Visibility) |
| `Private/PlaytestOpsLook.cpp` | how a thing is drawn (meshes, effects, lights, animation), for `view` and `watch` |
| `Private/PlaytestOpsWatch.cpp` | `watch`: what changes over a stretch of game time |
| `Private/PlaytestOpsWorlds.cpp` | `counterpart` and `read_worlds`: an actor's copy in another Play In Editor world, and the same fields of every copy read in one frame |
| `Private/PlaytestDetectors.cpp` | the in-engine bug detectors |
| `Private/PlaytestScreen.cpp`, `Private/PlaytestUI.cpp` | reading what is on screen (widgets and text) and clicking or dragging game UI |
| `Private/PlaytestCodex.cpp` | the codex ops: exporting the project's game logic and data for the agent to research, its AngelScript (`Script/**/*.as`) with its C++ |
| `Private/PlaytestMedia.cpp` | `record` and `capture`: the game viewport's part of its window's back buffer, read back with `FRHIGPUTextureReadback` on the render thread, scaled and JPEG-encoded on a pool thread |
| `Public/PlaytestPreferences.h`, `Private/PlaytestPreferences.cpp` | `preferences.json` (local Jev configuration and setup state), `autopilot.env` (Coding Agent and LLM provider configuration), and the agent service's usage counts |
| `Public/PlaytestAgentService.h`, `Private/PlaytestAgentService.cpp` | the agent service the editor starts: finding the `autopilot` command, its start and install command lines, `brain.json` and its process, the logs; `FPlaytestAgentService` starts, installs and watches it |
| `Public/PlaytestInspect.h`, `Private/PlaytestInspect.cpp` | parsing the policy log messages (`jev`, `memory`, `memories`) off the game thread |
| `Public/PlaytestJson.h`, `Private/PlaytestJson.cpp` | JSON reading and writing, and converting Unreal properties to and from JSON |
| `Private/PlaytestInternal.h` | declarations shared by the files above |
| `Private/PlaytestInspectTests.cpp` | automation tests for the policy log parsing |
| `Private/PlaytestPreferencesTests.cpp` | automation tests for `preferences.json`, `autopilot.env` (with the Coding Agent and LLM provider picked: each provider's key line, Claude Code's and Codex's fixed ones, empty keys, other providers' lines kept) and the usage counts |
| `Private/PlaytestAgentServiceTests.cpp` | automation tests for finding, starting and installing the agent service (with stand-in processes), which one a release download runs (its own: installed or updated first, PATH ignored, an older one running replaced; only `autopilot` or Python programs stopped), the account frames (with `coding_agent` and `llm_provider`, the dropdowns' start and the saved keys' line), removing Autopilot: `autopilot uninstall`'s command lines, the local settings folder removal when no installer is available (optional memory removal), nothing started or installed until Set up again (`AgentService.Uninstall`), and the command run from the temporary folder, its exit code shown (`AgentService.UninstallProcess`, with a stand-in) |

**`Source/AutopilotPlaytestEditor`** (editor only): the Autopilot tab.

| file | what it holds |
|---|---|
| `Private/AutopilotPlaytestEditorModule.cpp` | registers the tab and toolbar button, and starts or stops Play In Editor for the agent |
| `Private/AutopilotSession.h/.cpp` | `FAutopilotSession`: the runs, their feed, results, usage, saved to `Saved/Autopilot/Runs/`; also keeps internal wording out of the UI |
| `Private/SPlaytestPanel.h/.cpp` | the tab's main widget: first-run setup (local configuration, agent service, optional first run), connect card, composer, live view, result, Settings page |
| `Private/SPlaytestPolicyLog.h/.cpp` | the policy log view |
| `Private/SPlaytestVideo.h/.cpp` | a run's recording in its result: the Media Framework player (`UMediaPlayer`, `UFileMediaSource`, `UMediaTexture` through a brush), letterboxed in its screen (230 px; 200 narrow), with its controls |
| `Private/AutopilotPanelTests.cpp` | editor automation tests for the local Jev setup, Coding Agent and LLM provider choices, run history, recordings, steering, findings, policy log, instructions, Design Brief, bug detectors, uninstall, run choices and responsive panel layout |
| `Private/AutopilotStyle.h/.cpp`, `Private/AutopilotWidgets.h` | the tab's look, the flat dark theme (dark only: flat fills, 1px rules, one amber accent `#f0873a`; every color a named token), its fonts (sizes in the design's px), icons, brushes (8px corners on plates, square controls, a pill only for the switch) and small shared widgets (buttons, tags, plates, the switch, the check box, the spinner, tooltips) |

**`Source/AutopilotCodex`** (editor only): the `AutopilotCodex` commandlet, which exports a project's Blueprints
(as pseudo-code), input assets, data tables and maps as text without the game running:

```
UnrealEditor-Cmd.exe <project>.uproject -run=AutopilotCodex -out=<dir> [-root=/Game[,/Other]] [-maxmaps=N] [-nomaps]
    [-progress=<file>]
```

`-progress` names a file it rewrites as it goes, `<done> <total>`: the assets and maps exported so far, of all those it
exports. The tab runs it with `Saved/Logs/AutopilotCodexExport.progress` and shows **Indexing files (done/total)** while
it runs; **Stop** ends it.

It lives in its own module because commandlets are looked up before `PostEngineInit` modules load.
`python -m autopilot codex` runs it for you.

| file | what it holds |
|---|---|
| `Private/AutopilotCodexCommandlet.h/.cpp` | the commandlet: `Main` finds the assets and writes each file and `summary.txt` |
| `Private/AutopilotCodexInternal.h` | declarations shared by the files below |
| `Private/AutopilotCodexText.cpp` | names, types and property values as text, and the properties that differ from a class's defaults |
| `Private/AutopilotCodexBlueprints.cpp` | `blueprints/*.txt`: a Blueprint's components, variables and defaults, and its graphs as pseudo-code |
| `Private/AutopilotCodexInputData.cpp` | `input/*.txt` and `data/*.txt`: input actions and mapping contexts, enums, structs, curves and data assets (`Main` writes data tables itself) |
| `Private/AutopilotCodexMaps.cpp` | `maps.txt`: the actors placed in each map |

`Resources/` holds the tab's icons and fonts, IBM Plex Sans (Regular, Medium, SemiBold) and IBM Plex Mono (Regular,
Medium), the bundled display font, and JetBrains Mono for the marks those two lack (● ◀ ▶ ◂ ▾) (the fonts are under the SIL Open Font
License; see the `*-OFL.txt` files next to them).

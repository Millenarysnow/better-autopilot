# Contributing to Autopilot

Thank you for your interest in improving Autopilot. This guide explains how to set up a development environment, run
Autopilot from a clone, what the tests cover, and how changes are reviewed and released.

## Ways to help

- **Report a bug.** Open an issue with what you ran, what you expected, and what happened. For a run that went
  wrong, `memory/<project>/runs/<run>/` holds the agent's log, the harness versions, the traces' summaries and the
  report: attach what you can share (it may quote your game's code).
- **Suggest a feature.** Open an issue describing the problem you want solved before writing a large change, so we
  can agree on the approach.
- **Send a pull request.** Small, focused pull requests are reviewed fastest.

## Requirements

- Python 3.12+, pip, and [uv](https://docs.astral.sh/uv/)
- [Bun](https://bun.sh)
- A project in Unreal 5 (5.4-5.8), Unity 6, Godot 4 (4.7 or later), or a place in Roblox Studio

## Development setup

```bash
git clone <your fork> autopilot && cd autopilot
uv venv
uv pip install -e ".[dev]"        # Autopilot, Claude Code's SDK, pytest and ruff
cp .env.example .env              # only needed to run real prompts; the tests need no keys
```

Run the checks the CI runs:

```bash
ruff check .                      # lint (ruff format . formats)
pytest                            # the Python tests: no game engine, no keys, no network
```

The Python tests use a simulated game (`tests/conftest.py`, `tests/navsim.py`), so they run anywhere in a couple of minutes. Tests should not require a model, a key or a real engine.

## Running from a clone

1. **Add the plugin to a game:**

   | Engine   | Plugin                                                                             | Install                                                               |
   | -------- | ---------------------------------------------------------------------------------- | --------------------------------------------------------------------- |
   | Unreal 5 | [plugin/unreal/Autopilot](plugin/unreal/Autopilot/README.md)                       | copy the folder into your project's `Plugins/` and reopen the project |
   | Unity 6  | [plugin/unity/com.ramenvr.autopilot](plugin/unity/com.ramenvr.autopilot/README.md) | Package Manager > _Add package from disk_ > its `package.json`        |
   | Godot 4  | [plugin/godot](plugin/godot/README.md)                                             | copy `addons/autopilot` into your project and enable it               |
   | Roblox   | [plugin/roblox](plugin/roblox/README.md)                                           | `python tools/build_roblox.py --install`, then reopen the place       |

2. **Start Autopilot:** `autopilot serve` (or `python -m autopilot serve`). It waits for the plugin on
   `ws://127.0.0.1:8765/v1/bridge`.
3. **Open Autopilot** in your editor (Unreal: the orange Autopilot icon; Unity: Window > Autopilot; Godot: the
   Autopilot dock; Roblox Studio: the Autopilot dock, Plugins > Autopilot) and go through the first-run setup, as in the [README](README.md#installing-pre-built-packages)'s
   step 3.
4. **Prompt Autopilot.** A prompt is one of four types (see the [README](README.md#usage)): an exploration ("Explore
   the crafting system in Lvl_Main"), a test ("Go through the currently open level and tell me everything that looks
   wrong"), a verification ("Verify that the tree shakes when you hit it with an axe") or a goal ("Kill the boss while
   keeping your health above 20% of its maximum value"). Autopilot starts the game, reads the project's code, tries
   things in the game and plays; then the game closes and the report opens.

The first prompt on a new game takes about 5–15 minutes: the agent reads the code, tries things, and plays a few
episodes. Later prompts reuse what it learned. To run Autopilot from your own Claude Code or Codex instead, run
`autopilot connect claude` or `autopilot connect codex` (or, for Claude Code,
`claude plugin install autopilot --marketplace ramenvr/autopilot`), then ask your agent to "Use Autopilot to ...".

To build the Unreal plugin for an engine built from source, in one command on Windows (uv and its Python come by
themselves; a clone needs Git, GitHub's **Download ZIP** works too):

```powershell
powershell -ExecutionPolicy Bypass -File tools\build_unreal.ps1 `
  -EngineDir "C:\path\to\UnrealEngine" `
  -PluginsDir "C:\path\to\YourProject\Plugins"
```

It builds Autopilot for that engine and installs it in the project as `Plugins\Autopilot\` (close the project's editor
first). Without `-PluginsDir` it only builds: copy `dist\Autopilot\` into `Plugins\` yourself. `dist\` also gets the zip for that engine build.

## Command line

```bash
autopilot serve                              # run what the editor's Autopilot tab starts (--port, default 8765;
                                             # --http-port, default the next one: plugins that talk HTTP, Roblox's)
autopilot play "Verify that ..."             # run one prompt when the plugin connects, exit with its result
autopilot codex --project path/to/Game       # build a project's codex without the game running
autopilot codex --project path/to/Game --out path/to/Game/Autopilot   # ... and export it with what runs learned
autopilot run memory/<project>/runs/<run>/harness.py --seconds 90   # replay a saved harness (no language model)
autopilot regress --project path/to/Game     # replay every CONFIRMED verification, no language model
autopilot regress --build Game.exe --game-folder <game>/Autopilot   # ... on a build of the game
autopilot play "Go through the level ..." --build Game.exe --game-folder <game>/Autopilot   # test a build
autopilot qa                                 # both in a window, for QA (Autopilot QA)
autopilot connect claude|codex [--remove]    # set up your own Claude Code or Codex to playtest through Autopilot,
                                             # on your own plan (its MCP server, `autopilot mcp`; a skill; a describer)
autopilot mcp                                # that MCP server (your agent starts it)
autopilot evolve --suite <suite> --project path/to/Game --candidates <file>
                                             # keep a change only if a locked suite does better
autopilot uninstall [--keep-memory]          # remove Autopilot from this computer and its local memories
                                             # (--keep-memory preserves them)
```

Exit codes: **0** confirmed or achieved, **2** denied, **3** inconclusive, **1** not achieved or an error. The plugins can
also start a run from the game's own command line (headless) for CI: each plugin's README lists its arguments.

## Configuration

Jev is configured locally in `preferences.json` under the `jev` object. Its fields are `provider`, `base_url`, `api_key`, `model`, `timeout`, and `headers`. `base_url`, `api_key`, and `model` are required. There is no implicit hosted provider fallback. The configuration path is `%LOCALAPPDATA%\Autopilot\preferences.json` on Windows, `~/Library/Application Support/Autopilot/preferences.json` on macOS, and `$XDG_CONFIG_HOME/Autopilot/preferences.json` or `~/.config/Autopilot/preferences.json` on Linux. See [docs/protocol.md](docs/protocol.md) for validation, local setup frames, and preferences updates.

Coding-agent settings and API keys are stored in `autopilot.env` next to `preferences.json`. In a source checkout, `.env` can hold development-only environment variables and keys. The process environment takes precedence over `.env`, while user settings are loaded for agent runs. Keep real keys out of commits.

Common environment variables include `AUTOPILOT_AGENT` (`opencode`, `claude`, or `codex`), `AUTOPILOT_OPENCODE_PROVIDER`, provider-specific API keys, `AUTOPILOT_MODEL`, `AUTOPILOT_TIMEOUT`, `AUTOPILOT_SANDBOX`, `AUTOPILOT_MEMORY`, `AUTOPILOT_BUN`, and engine paths such as `AUTOPILOT_UNREAL`, `AUTOPILOT_UNITY`, and `AUTOPILOT_GODOT`. `.env.example` documents development values. `AUTOPILOT_JEV_MODEL` can override the locally configured model for a run.

## Repository layout

| Path                                                                                           | What it is                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| ---------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `autopilot/`                                                                                   | the Python package                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        |
| `autopilot/cli.py`                                                                             | the command line (`autopilot serve`, `play`, `codex`, `run`, ...)                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| `autopilot/bridge.py`                                                                          | the WebSocket link to the plugin (its protocol: `PROTOCOL`, the messages it sends and reads)                                                                                                                                                                                                                                                                                                                                                                                                                              |
| `autopilot/agents/`                                                                            | the agents: `session.py` (instructions and game tools they share), `opencode.py` (with `opencode_host/`), `claude_code.py`, `codex.py` (with `codex_tools.py`, and `files.py`: its file tools), `external.py` (your own Claude Code or Codex); `toolserver.py`, the game tools over localhost; `feed.py`, the activity the plugins' Feed tab shows                                                                                                                                                                        |
| `autopilot/mcp.py`, `autopilot/connect.py`, `autopilot/assistants/`                            | `autopilot mcp`, `autopilot connect` and the skill it installs                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| `autopilot/vision.py`                                                                          | describes the game's frames for a request about how something looks                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| `autopilot/watch.py`                                                                           | looks while a harness plays: the recording's last seconds answered as questions (Jev with the frames, else the vision model) for the harness and the trace, each death reviewed at the episode's end                                                                                                                                                                                                                                                                                                                       |
| `autopilot/workflows.py`, `autopilot/workflows/`                                               | the playbook a run of each kind follows, in its briefing; a project's own in `memory/<project>/workflows/`                                                                                                                                                                                                                                                                                                                                                                                                                  |
| `autopilot/runtime.py`                                                                         | plays a harness: asks Jev, runs the chosen action, writes the trace                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| `autopilot/regress.py`                                                                         | regression replay: keeps each CONFIRMED verification's harness and plays it again without a language model (`autopilot regress`)                                                                                                                                                                                                                                                                                                                                                                                          |
| `autopilot/qa.py`, `autopilot/qa_theme.py`                                                     | Autopilot QA (`autopilot qa`): a window that replays a game's regressions on a build of it (`autopilot regress --build`) and runs Testing prompts on it (`autopilot play --build`), in the editor tab's theme                                                                                                                                                                                                                                                                                                              |
| `autopilot/gamefolder.py`                                                                      | a game's Autopilot folder (`<game>/Autopilot`): its codex and what runs learned, exported with the game (`autopilot codex --out`) and brought into another machine's memory before a run on a build                                                                                                                                                                                                                                                                                                                         |
| `autopilot/kit/`                                                                               | what harnesses are written with: game reads and inputs, controllers (`walk_to`, `look_at`, ...) timed by the game's clock (`clock.py`), input sequences the game runs itself (`moveset`, `jump_at`), the `Harness` contract                                                                                                                                                                                                                                                                                                 |
| `autopilot/KIT.md`                                                                             | the kit's reference, as the agent reads it                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| `autopilot/evolve.py`                                                                          | `autopilot evolve`: one change at a time to the prompt, the kit's reference, a constant or lib.py, kept only if a locked bench suite does better                                                                                                                                                                                                                                                                                                                                                                          |
| `autopilot/codex.py`                                                                           | builds a project's codex (its code and assets as text)                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| `autopilot/engines/`                                                                           | one adapter per engine: project files, coordinate frames, headless launch; Roblox's (`roblox.py`, with `roblox_mcp.py` and `roblox.luau`) is also the connector that plays a place through Roblox Studio's MCP server ([docs/roblox-mcp.md](docs/roblox-mcp.md))                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| `autopilot/sandbox.py`                                                                         | runs model-written code in a separate process                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| `autopilot/words.py`                                                                           | the words the user reads: internal names rewritten in plain words (`plain_words`)                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| `autopilot/telemetry.py`, `autopilot/media.py`, `autopilot/redact.py` | local run usage, recordings, stills, and redaction                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| `autopilot/account.py` | local account/setup protocol frames and Jev preferences validation                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| `autopilot/uninstall.py`                                                                       | `autopilot uninstall`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| `plugin/`                                                                                      | the Unreal (`unreal/Autopilot`), Unity (`unity/com.ramenvr.autopilot`), Godot (`godot/addons/autopilot`) and Roblox Studio (`roblox`) plugins, each with a README giving its source map and how to build and test it; and `claude-code/`: Autopilot's Claude Code plugin (listed in `.claude-plugin/marketplace.json`)                                                                                                                                                                                                                              |
| `packaging/standalone/`                                                                        | the downloads' installers and README                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| `bench/`                                                                                       | runs a suite of prompts against a headless copy of a game and scores it                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| `tools/`                                                                                       | `package_release.py`, which makes the downloads, `release.py`, which publishes them as a GitHub Release, and `check_download.py`, `engine_smoke.py`, `uninstall_e2e.py`, which try them; `build_unreal.ps1`, the Unreal plugin for any engine build; `build_roblox.py`, the Roblox Studio plugin as one `.rbxmx`, and `roblox_dev.py`, its development loop in Studio; `fresh_setup.py`, to see the first-run setup again; `probe.py` and `rc.py`, for looking into a running game by hand; `net_smoke.py`, a multiplayer Unreal game; `training_data.py`, which reads runs' data |
| `tests/`                                                                                       | the Python tests (no engine needed): `pytest`                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |

`autopilot/bridge.py` and the plugins' link code are the contract between the plugins and Autopilot. A change to a
message or a request must keep working with all three plugins.

## Coding guidelines

- **Match the code around you**: its naming, comment density and idiom. Python follows ruff's rules at a line length
  of 120 (see `pyproject.toml`).
- **Comments explain why**, in plain English. Docstrings say what a function returns and what its arguments mean.
- **Keep the brain game-agnostic.** Nothing in `autopilot/` (code, prompts, examples, `KIT.md`) may name a specific game,
  its objects or its numbers. Illustrate a rule with an invented game. Autopilot must learn each game from its code at run
  time.
- **Keep the user-facing words consistent.** Use terms like _agent_, _policy_, _action_, _observation_. `autopilot/words.py` (`plain_words`) rewrites internal names in reports.
- **Add a test** for a bug fix or a new behavior, in `tests/` for Python. Engine-plugin changes are tested by the
  plugin's own tests (see its README).
- **Don't break the protocol.** The protocol is versioned (`protocol: 1`); add optional fields rather than changing
  existing ones.

## Regression replay

When a run reports a claim CONFIRMED (`agents/session.py`, `finish`), the harness of the episode that showed it is kept
as a regression: a folder per run holding the harness, a snapshot of the project's lib.py, and `regression.json` (the
claim, the episode's end state and evidence, and Jev's picks in order), in `memory/<project>/regressions/<run>/`
(`AUTOPILOT_REGRESSIONS` moves them). Nothing goes into the game's own folder by itself: `autopilot codex --project
<source> --out <game>/Autopilot` exports them, with the code index and memory (see [Testing a build](#testing-a-build)),
into `<game>/Autopilot/regressions/<run>/` beside its `.uproject`, `Assets/` or `project.godot`, to commit with the game
(a Godot project gets a `.gdignore` there, so it never imports them). A replay of the project lists the game's folder's
and the memory's. Only an episode that started from a restarted level is kept: one that went on from where an
earlier one left play needs state a replay can't rebuild.

```bash
autopilot regress --project path/to/Game      # starts the game headless, replays every regression of the project
autopilot regress --no-launch                 # waits for the editor's plugin instead
autopilot regress --project path/to/Game --regressions <folder> --json results.json
autopilot regress --build path/to/Game.exe --regressions <game>/Autopilot/regressions   # a build: no editor, no project
autopilot regress --build path/to/Game.exe --watch --only <run id>   # in a window, one regression
```

**On a build.** `--build` starts a built game instead of the project: an Unreal packaged game, a Unity player or a Godot
export (a macOS `.app` too), told apart by the files beside it (`Engine.is_build`). It must be a Development build,
which carries the Autopilot plugin (Unreal: not Shipping; Unity: Development Build ticked, or the `AUTOPILOT_PLAYTEST`
scripting symbol): a release build has no plugin and never connects, which the command reports after
`--connect-timeout` (180 s), or at once when the game ends first. The game runs headless unless `--watch`, and listens on
a free port. Nothing else is needed on that machine (no editor, no project) but the decision model a replay asks: a
a valid local `preferences.json["jev"]` configuration (none with `--recorded`), so a QA
machine or CI replays the regressions exported and committed with the game on each build. Each replay's trace and `results.json` go
to `--out` (default a new `regress/<time>` folder in Autopilot's settings folder), never into the regressions folder;
`--events` also prints each step as a line of JSON.

**Autopilot QA** (`autopilot qa`, `autopilot/qa.py`) is a window for QA engineers, in the editor tab's theme. Choose
the build and the game's Autopilot folder (`<game>/Autopilot`; its `regressions/` folder works too), then:
- **REPLAY**: press Replay all (or select some and Replay selected), watch each regression come in as OK, FAIL (with
  why) or FLAKY, read a result's details (with what changed) and the command's log, and open the results folder. It runs `autopilot
  regress --build ... --events`.
- **TEST**: write what to test (a Testing prompt is there to start from), set the time limit, press Run test, follow the
  run's activity, and read its findings and summary when it reports. It runs `autopilot play ... --build ...
  --game-folder ... --events` (see [Testing a build](#testing-a-build)).

It follows each command's events, so it shows what CI gets, and remembers its choices in `qa.json` in the settings
folder.

A replay restarts the level the regression was played on (its `map`: the run's level, else the one the editor played;
a harness's `start_map` wins) and plays the saved harness through the runtime, as an episode does, with no agent. Its
decisions are Jev's, live, as the episode's were: the harness is code, and what to do next is decided from what the
game shows now, so bots that move differently or an enemy elsewhere don't throw it off. It requires valid local Jev
configuration for live decisions. `--recorded` replays the recorded picks instead (`regress.ReplayJev`, no
model at all), for a game that plays the same every time. A replay passes when the episode ends done: the harness's
own success condition, which is the claim. It says why when it doesn't (`ended running (stalled), not done`).
Nothing else in the evidence is compared (rounds left, who holds an objective at the end, the name an object
spawned in play gets, how long it took vary with play, and the claim is none of them), but what changed is listed
with the result (`differs`): booleans and strings that differ, with Blueprint object names by class
(`BP_Rifle_C_2147469854` is `BP_Rifle_C`: a packaged build numbers the objects it spawns differently from the
editor), and numbers that moved beyond the regression's `tolerance` (0.25 relative). A regression's own `ignore`
list leaves keys out of it. One that doesn't pass is played again (`--retries`,
default 2: up to 3 tries) and passes on the first try that does: a claim that something can happen holds once play
shows it, and a game with bots doesn't always give the chance. With `--recorded` every try plays the same, so a pass
after a failed try is reported FLAKY, which usually means its harness reads the game too tightly. It imports the project's lib.py as it is now, so a change to lib.py that breaks an old verification shows
(`--frozen-lib`: each regression's own snapshot). `--seconds` caps each episode (default as long as the recorded one was
allowed, else 3x the recorded one; at least 20 s). A replay plays on through a stall (no progress for a while), which in a run hands the plan back to the agent, and ends early only when the player stands still with no input sent; the result notes the stalls it played through. A build starts in its default map, often a menu: `--level /Game/Maps/Arena` replays a regression saved before
regressions kept their level in that level. The command exits 0 when every regression passes, 1 otherwise.

## Testing a build

Any prompt (an exploration, a Testing prompt such as "Go through the level and tell me everything that looks wrong",
a goal, a claim) plays on a Development build as it does in the editor:

```bash
autopilot play "Go through the level and tell me everything that looks wrong" --build path/to/Game.exe \
    --game-folder <game>/Autopilot --time-limit 20 [--watch] [--events]
```

The build's plugin answers everything a run plays with, and its bug detectors run in the game. Unlike a replay, a run
calls models: it needs the local Jev configuration and coding-agent credentials, and uses those providers' accounts.

**The game's source matters.** A run reads the game's code index (the codex: the game's code, Blueprints, scenes or
data as text), and a build carries no source. Without a codex a run still plays and the detectors still report, but it
only sees what the game shows and the actors' state, and can't tell a bug from intended behavior. So the codex is made
from the source and travels with the game, in its Autopilot folder (`autopilot/gamefolder.py`):

```
<game>/Autopilot/
    regressions/    CONFIRMED verifications, copied from the memory (see Regression replay)
    codex/          the code index
    memory/         what runs learned: notes.md, lib.py
    export.json     when and from where the folder was exported
```

`autopilot codex --project <source> --out <game>/Autopilot` makes it with no editor open (Unreal: the AutopilotCodex
commandlet, headless; Unity: the editor in batch mode; Godot: the project's files), so the CI job that builds the game
can export its codex beside the build; a developer's machine exports what its runs learned and its regressions the same
way (a run already in the folder is replaced, the others there stay). A run on a
build given `--game-folder` first brings the folder into this machine's memory of the game: the codex when this machine
has none or the export is newer; notes.md and lib.py when this machine has none, or when the folder's changed and this
machine's didn't (what runs here learned is never overwritten; both changed: this machine's is kept, and the run says
so). A build never prunes this machine's codex either: what its plugin lists is the few files it carries, not the
project. `--time-limit` is the run's whole time limit; the build starts headless (no picture: nothing visual is checked)
unless `--watch`; `--events` prints the run's status, activity and, at the end, its report (summary, findings, cost,
the run's folder) as lines of JSON.

## Changing the agent's instructions

The agent's instructions (`autopilot/agents/session.py`, `SYSTEM`) and the kit's reference (`autopilot/KIT.md`) decide how
well Autopilot plays. Changes to them are judged by results: describe in the pull request which games and prompts you ran
before and after, and how the outcomes changed. `bench/run_autopilot.py` runs a suite of prompts against a headless copy of
a game. Report results on games you didn't tune the change on.

### The user's instructions for a game

A project's `memory/<project>/workflows/all.md` is the user's: how to play this game, typed in each plugin's Settings
box "Instructions for Autopilot" (at most 8,000 characters) or written by hand, as UTF-8 (a file in another encoding is
never shown in the box as empty or replaced from it: the box says why, and the briefing still shows it, saying so). Every
agent run's briefing (verify, goal, explore; not play, run or regress) shows it as "How to play this game", apart from
the workflow for the request (`autopilot/workflows.py`).
A save waits for the project's lock while it places files. The plugins read and save it through
the agent service's `instructions` frame (`autopilot/cli.py`, `autopilot/instructions.py`), offered in the welcome's
features as `"instructions"`; a plugin connected to an agent service without it shows the box read-only and says to
update Autopilot. Autopilot's agents' file tools can't write it: keep `workflows/` out of what `autopilot/agents/files.py`,
the Claude Code guard and OpenCode's rules let them write (`tests/test_instructions.py` fails otherwise). The harness and
probe code an agent writes runs as Python (`autopilot/sandbox.py`), which those rules don't cover.

## Evolve

`autopilot evolve` searches for such changes for you, in the manner of autoresearch: one change at a time, measured on a
locked bench suite, kept only when the suite does better, everything logged.

```bash
autopilot evolve --show "prompt:Rules"            # what a target holds now
autopilot evolve --suite bench/example.json --project path/to/Game --candidates experiments.json [--parallel 2]
    [--repeats 2] [--noise 3] [--holdout held-out.json] [--memory memory/<project> [--cold-and-warm]]
    [--regressions memory/<project>/regressions] [--out bench/evolve]
autopilot evolve --suite bench/example.json --project path/to/Game --target "kit:The plan" --propose 5
    [--direction where-it-fails.md]
```

- **Targets**, one per experiment: `prompt:<n or first words>` (a paragraph of `SYSTEM`), `kit:<heading>` (a section of
  KIT.md), `const:<module.NAME>` (a module-level constant, e.g. `const:kit.control.SONAR_EVERY`), `lib:<function>` (a
  function of the project's lib.py); `@file` names another file. A change is checked before it runs (the prompt keeps its
  `{format}` fields, a constant's value is a literal, the file compiles), and nothing under `bench/`, `tests/` or a
  regressions folder can be one.
- **The decision**: each experiment runs the suite (`bench/run_autopilot.py`, `--parallel` prompts at a time, averaged
  over `--repeats`) and keeps the change only when the pass rate rises, or, at an equal pass rate, time or tokens fall by
  `--min-gain` (2%) without the other rising as much. With `--regressions` (it replays them with `autopilot regress`), a
  change that makes a regression fail that passed before is reverted too. Otherwise the file is put back byte for byte.
- **Noise**: runs vary, and on a small suite one prompt flipping looks like a 10% win. The baseline is measured
  `--noise` times (3 by default; 0: off), and a change must beat that spread: a pass rate must rise by more than the
  baseline's own spread, and time or tokens must fall by more than theirs. A change that wins is measured again and kept
  only if it wins again (`--no-confirm` turns that off).
- **Out of sample**: `--holdout` names a second suite (locked too) that proposals never see: a change the suite likes
  but that does worse there is reverted. Use other prompts and, better, another game.
- **Cold and warm**: by default each prompt starts with a fresh memory (cold: a game Autopilot has never played).
  `--memory memory/<project>` starts each one from a copy of that frozen memory instead (warm: what earlier runs
  learned, failures included, the same for every experiment), and `--cold-and-warm` measures both, reported apart.
  The bench takes the same `--memory`.
- **The changes** come from a candidates file (`{"experiments": [{"target", "text" | "file", "note"}]}`) or from a model
  (`--target ... --propose N`), shown the target, the suite's misses grouped by how they went wrong (with their
  evidence) and what was tried on it before. `--direction` gives it your own notes on where Autopilot fails, ahead of
  the numbers: the loop measures ideas carefully; where to look is still a person's call. Structural ideas (a new kind
  of controller) belong in a candidates file, written by hand, for the loop to measure.
- **The log**, in `--out` (default `bench/evolve/`): `experiments.jsonl` and `experiments.md` (a row each: the target, the
  diff, the metrics before and after, the decision and why) and `diffs/`. The suite's hash is locked in `suite.lock` on
  the first run: a changed suite is refused (`--relock` starts a new lock).
- **Safety**: files are written in one step; Ctrl+C puts the target back at once, and an experiment the loop was killed
  in is put back when it next starts. Kept changes stay in the working tree as ordinary edits: review them, and report
  results on games the suite didn't tune them on, as above.

## Adding an engine

Supporting another engine takes two parts:

1. **A plugin** that speaks the protocol (`autopilot/bridge.py`): it connects out to Autopilot, answers the requests
   (the engine-neutral ops and the kit frame the other plugins answer), sends events, and exports the project's code.
   The Unity and Godot plugins are the best models. A plugin whose parts can't reach each other inside the engine
   (Roblox Studio's edit, server and client DataModels) joins them through the brain's pipe, and one that can't keep a
   WebSocket open talks HTTP (both in `autopilot/bridge.py`).
2. **An adapter** in `autopilot/engines/`: a subclass of `OpEngine` (`autopilot/engines/base.py`) that knows the project's
   layout, which files go into the codex, how to convert coordinates, how to launch the game headless, and the
   engine's section of the kit reference (`<engine>.md`). Register it in `autopilot/engines/__init__.py` and add tests
   like `tests/test_godot.py`.

An engine whose editor offers an MCP server can start without a plugin, as `roblox-mcp` does: a connector process that
speaks the protocol to the brain and turns its requests into the editor's tool calls
(`autopilot/engines/roblox_connector.py`, tested against a stand-in server in `tests/test_roblox_connector.py`).

## Adding an agent

An agent is a module in `autopilot/agents/` with an `implement(game, project, prompt, ...)` function that returns the
report. Use `session.open_session`, `session.first_message` and `session.finish` so it shares the instructions,
briefing and tools with the others (`session.TOOL_SPECS` has the tools' names, descriptions and input schemas), then
add it to `autopilot/agents/__init__.py`. An agent that runs in another process reaches the game tools over localhost
through `toolserver.ToolServer`, as OpenCode's and Codex's do. Test it with a stand-in for the agent, as
`tests/test_opencode.py` does: no model, key or agent program in the tests.

The OpenCode agent's host (`autopilot/agents/opencode_host/`) pins its packages: to move to a new OpenCode version,
change the versions in its `package.json`, run `bun install` there and commit `package.json` and `bun.lock` together.

## Continuous integration

Every pull request runs (`.github/workflows/`):

- **CI**: `ruff check .` and `pytest` on Linux, Windows and macOS with Python 3.12 and 3.13, and `tests/test_codex.py` with
  the `codex` extra installed (a whole Codex run against a stand-in for OpenAI's API).
- **Commit Lint**: the pull request's title must be a [conventional commit](https://www.conventionalcommits.org/)
  (`<type>(<scope>): <description>`, e.g. `fix(unity): ...`, `feat(plugins): ...`).
- **Download**, when the brain, the packaging or the Godot or Unity plugin changes: packages the Godot and Unity downloads
  and installs and plays one, on Windows and on macOS (Apple Silicon and Intel), on computers that have never had
  Autopilot (`tools/check_download.py`).
- **Uninstall e2e**, when the brain, the packaging or the Godot plugin changes: _Remove from this computer_ end to end on
  Linux, macOS and Windows (`tools/uninstall_e2e.py`).

CI runs lint and tests on supported Python versions and operating systems.

## Pull requests

1. Create a branch from `main`.
2. Make your change, with tests and documentation.
3. Run `ruff check .` and `pytest`.
4. Open the pull request with a conventional-commit title and a description of the problem and the change. Link the
   issue if there is one.

Every pull request to `main` needs a code owner's approval (`.github/CODEOWNERS`) and the checks above to pass.

By contributing, you agree that your contributions are licensed under the [Apache License 2.0](LICENSE).

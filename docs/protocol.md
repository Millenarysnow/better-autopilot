# Account and setup protocol

The Python agent service exchanges JSON frames with editor plugins over the local bridge. The `account`
and `setup` features in `welcome.features` advertise local configuration support. The service sends an
`account` frame after connecting, after processing a settings write, and in response to `{"type":"account"}`.

## Account

```json
{
  "type": "account",
  "mode": "own_keys",
  "coding_agent": "opencode",
  "llm_provider": "anthropic",
  "keys": {"decision": "••••1234", "llm": "••••5678"},
  "jev": {
    "configured": true,
    "provider": "custom-jev",
    "base_url": "https://jev.example.com",
    "model": "jev-1.13.0",
    "timeout": 1.5,
    "api_key": "••••1234",
    "error": ""
  },
  "run_choices": {
    "agents": [{"id": "opencode", "label": "OpenCode", "models": [{"id": "claude-opus-5-5", "label": "Claude Opus 5.5"}]}],
    "chosen": {"agent": "opencode", "model": "claude-opus-5-5"}
  }
}
```

`mode` is `own_keys` when Jev is valid and ready, and `none` otherwise. An LLM key may still appear in `keys.llm` when Jev is invalid.
`coding_agent` is `opencode`, `claude`, or `codex`. `llm_provider` is `anthropic`,
`openai`, `opencode`, `openrouter`, `deepseek`, or `google`. The decision mask appears
in both `keys.decision` and `jev.api_key`. Keys shorter than eight characters appear as `null`.
When Jev is unconfigured or invalid, `jev.configured` is false, the decision key is `null`, and `jev.error` identifies the preferences path and field to fix without exposing the key. Supplied non-sensitive `provider`, `base_url`, `model`, and `timeout` values are retained for editing. A valid configuration has an empty `jev.error`. Header values are kept in the local file.

`run_choices.agents` lists locally available agent and model pairs. `chosen` can be `null`.
When `command_line` is true, the picker starts on `chosen` because `serve --model` set the model.
For an editor run, a valid selection in the start frame takes precedence, followed by the command-line
model, the saved run choice, and the local coding agent settings.

## Setup

```json
{
  "type": "save_setup",
  "coding_agent": "opencode",
  "llm_provider": "anthropic",
  "jev": {
    "provider": "custom-jev",
    "base_url": "https://jev.example.com",
    "model": "jev-1.13.0",
    "api_key": "your-jev-key"
  },
  "keys": {"llm": "your-coding-agent-key"}
}
```

The service accepts writes from loopback connections. It replies with `{"type":"setup_saved","ok":true}`
or `{"type":"setup_saved","ok":false,"message":"..."}`, then sends the current account frame.
The setup merges `jev` into `preferences.json`, sets `version` to 1 and `onboarded` to true,
and atomically replaces the file. It also writes `AUTOPILOT_AGENT`, `AUTOPILOT_OPENCODE_PROVIDER`, and
any supplied coding-agent key to `autopilot.env`. Claude Code uses Anthropic and Codex uses OpenAI.
An empty `jev.api_key` preserves the previous valid Jev key when one exists. An empty or omitted
`keys.llm` preserves the existing LLM key.

## Preferences

```json
{
  "type": "save_preferences",
  "run_choice": {"agent": "opencode", "model": "claude-opus-5-5"},
  "jev": {"timeout": 3.0, "headers": {"X-Tenant": "playtest"}}
}
```

Supply `run_choice`, `jev`, or both. The service stores one local run choice and validates it against
the available pairs. The `jev` object updates only the supplied fields at that level. Supplying
`headers` replaces the header map. The service validates the resulting configuration before writing
and preserves unknown preference fields. The reply is `preferences_saved` with `ok` and, on failure,
`message`, followed by an account frame.

## Jev configuration file

On Windows, the defaults are `%LOCALAPPDATA%\Autopilot\preferences.json` and the adjacent `autopilot.env`.
On macOS, the directory is `~/Library/Application Support/Autopilot`. On Linux, it is
`$XDG_CONFIG_HOME/Autopilot` or `~/.config/Autopilot`.

| `jev` field | Validation |
| --- | --- |
| `base_url` | Required HTTP or HTTPS URL with a host. Trailing slashes are removed. |
| `api_key` | Required non-empty printable ASCII string without whitespace, quotes, or `#`. |
| `model` | Required non-empty string, read only from `preferences.json`. |
| `provider` | Optional display name. Defaults to the empty string. |
| `timeout` | Optional positive finite number of seconds. Defaults to 1.5. |
| `headers` | Optional object with HTTP header names and ASCII string values. Defaults to an empty object. |

Live decision calls require a valid configuration. Errors identify the local file path and the field to fix.
Run artifacts, recordings, and project memory stay in the local run and memory directories.
